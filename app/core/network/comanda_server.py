"""Servidor LAN de comandas para meseros (pre-APK Android).

Un socket TCP simple con protocolo JSON una-línea-por-petición. El APK de
meseros se conecta a ESTE PC (IP de la red local + puerto configurado en
Ajustes → Cocina / Red) y puede:

    {"action": "ping"}                          → estado del servidor
    {"action": "login", "role": "mesero|cocina", "user": "Ana", "pin": "1234"}
                                                → inicia sesión el personal
                                                  dado de alta en la PC
    {"action": "waiters", "role": "…"}          → personal de alta (login APK)
    {"action": "menu"}                          → productos disponibles
    {"action": "new_comanda", …}                → envía una comanda (mesero)
    {"action": "comandas", "status": "…"}       → lista comandas (cocina lee
                                                  las órdenes con polling)

Respuesta: una línea JSON con {"ok": true|false, …}. Si se configura un
PIN (Ajustes → Cocina / Red), toda petición debe incluir "token": el PIN.
"""
from __future__ import annotations

import json
import socket
import threading
from typing import Any, Optional

MAX_MESSAGE = 64 * 1024


class ComandaServer:
    """Servidor TCP en hilo propio; emite `bus.comandasChanged` al recibir."""

    def __init__(self, comanda_service: Any, catalog_service: Any,
                 bus: Any, settings: Any,
                 customer_service: Any = None,
                 waiter_service: Any = None) -> None:
        self._service = comanda_service
        self._catalog = catalog_service
        self._bus = bus
        self._settings = settings
        self._customers = customer_service  # puntos de fidelidad (opcional)
        self._waiters = waiter_service      # meseros con PIN (opcional)
        self._server: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = threading.Event()
        self._lock = threading.Lock()
        self.received_count = 0
        # Dispositivos APK conectados: ip → {role, name, last_seen}
        self._devices: dict[str, dict] = {}
        # Hook opcional: la PC notifica en vivo cada comanda nueva
        self.on_new_comanda = None

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        try:
            return bool(self._settings.get("comandas.enabled", True))
        except Exception:
            return True

    @property
    def port(self) -> int:
        try:
            return int(self._settings.get("comandas.port", 5510) or 5510)
        except (TypeError, ValueError):
            return 5510

    def _token(self) -> str:
        try:
            return str(self._settings.get("comandas.token", "") or "").strip()
        except Exception:
            return ""

    def is_running(self) -> bool:
        return self._running.is_set()

    def start(self) -> bool:
        """Abre el puerto y atiende conexiones en un hilo demonio."""
        if not self.enabled:
            return False
        with self._lock:
            if self._running.is_set():
                return True
            try:
                server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                server.bind(("0.0.0.0", self.port))
                server.listen(8)
                server.settimeout(1.0)
            except OSError as exc:
                from app.application import log  # noqa: PLC0415

                log.error("No se pudo abrir el puerto %s para comandas: %s",
                          self.port, exc)
                try:
                    server.close()
                except Exception:
                    pass
                return False
            self._server = server
            self._running.set()
            self._thread = threading.Thread(
                target=self._accept_loop, name="ComandaServer", daemon=True)
            self._thread.start()
            from app.application import log  # noqa: PLC0415

            log.info("Servidor de comandas escuchando en el puerto %s", self.port)
            return True

    def stop(self) -> None:
        with self._lock:
            self._running.clear()
            server, self._server = self._server, None
        if server is not None:
            try:
                server.close()
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def _accept_loop(self) -> None:
        while self._running.is_set():
            server = self._server
            if server is None:
                break
            try:
                client, addr = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._serve_client,
                             args=(client, addr), daemon=True).start()

    # ------------------------------------------------------------------
    # Atención de clientes
    # ------------------------------------------------------------------

    def _serve_client(self, client: socket.socket, addr) -> None:
        try:
            client.settimeout(10)
            buffer = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                buffer += chunk
                if b"\n" in buffer:
                    line, _, rest = buffer.partition(b"\n")
                    buffer = rest
                    break
            if len(buffer) > MAX_MESSAGE or len(line) > MAX_MESSAGE:
                raise ValueError("Mensaje demasiado grande")
            request = json.loads(line.decode("utf-8", errors="replace"))
            response = self.handle(request, source=str(addr[0]))
            client.sendall(
                (json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            self._safe_send(client, {"ok": False, "message": f"Petición inválida: {exc}"})
        except OSError:
            pass
        except Exception as exc:  # noqa: BLE001 — nunca tumbamos el servidor
            self._safe_send(client, {"ok": False, "message": f"Error interno: {exc}"})
        finally:
            try:
                client.close()
            except Exception:
                pass

    @staticmethod
    def _safe_send(client: socket.socket, payload: dict) -> None:
        try:
            client.sendall(
                (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Protocolo
    # ------------------------------------------------------------------

    def devices(self) -> list[dict]:
        """Dispositivos APK vistos en los últimos 10 minutos."""
        import time

        now = time.time()
        with self._lock:
            rows = [
                {"ip": ip, "role": d["role"], "name": d["name"],
                 "last_seen": d["last_seen"]}
                for ip, d in self._devices.items()
                if now - d["last_seen"] < 600
            ]
        rows.sort(key=lambda d: d["name"])
        return rows

    def _remember_device(self, source: str, role: str = "", name: str = "") -> None:
        import time

        if not source:
            return
        with self._lock:
            known = self._devices.get(source, {})
            self._devices[source] = {
                "role": role or known.get("role", ""),
                "name": name or known.get("name", ""),
                "last_seen": time.time(),
            }

    def handle(self, request: dict, source: str = "") -> dict:
        """Procesa una petición del protocolo (útil también para tests).

        Roles de la APK: «mesero» envía comandas y gestiona mesas;
        «cocina» las recibe/avanza. La PC administra el menú y la BD.
        """
        action = str(request.get("action") or "")
        token = str(request.get("token") or "").strip()
        expected = self._token()
        if expected and token != expected:
            return {"ok": False, "message": "PIN incorrecto."}
        self._remember_device(source, str(request.get("role") or ""),
                              str(request.get("device_name") or ""))

        if action == "register_device":
            # La APK se presenta al abrir (rol: mesero | cocina). El mesero
            # envía su nombre (+PIN si lo tiene) para identificarse.
            role = str(request.get("role") or "")
            if role not in ("mesero", "cocina"):
                return {"ok": False,
                        "message": "Rol inválido (usa «mesero» o «cocina»)."}
            waiter_name = str(request.get("waiter") or "").strip()
            if role == "mesero" and waiter_name and self._waiters is not None:
                found = self._waiters.verify(waiter_name,
                                             str(request.get("pin") or ""))
                if found is not None:
                    device = self._devices.setdefault(source, {})
                    device["waiter"] = found["name"]
                    return {"ok": True, "waiter": found["name"],
                            "message": f"Dispositivo registrado como {role} "
                                       f"({found['name']})."}
                if self._waiters.name_exists(waiter_name):
                    return {"ok": False,
                            "message": "PIN del mesero incorrecto."}
                if self._waiters.list_waiters(only_active=True):
                    return {"ok": False,
                            "message": "Mesero no registrado en la PC."}
                return {"ok": True,
                        "message": f"Dispositivo registrado como {role}."}
            return {"ok": True,
                    "message": f"Dispositivo registrado como {role}."}

        if action == "login":
            # INICIO DE SESIÓN DE LA APK: la PC valida si el usuario está
            # dado de alta (rol mesero o cocina) y su PIN es correcto.
            role = str(request.get("role") or "mesero").strip().lower()
            if role not in ("mesero", "cocina"):
                return {"ok": False,
                        "message": "Rol inválido (usa «mesero» o «cocina»)."}
            name = str(request.get("user") or request.get("waiter")
                       or "").strip()
            pin = str(request.get("pin") or "")
            if self._waiters is None:
                return {"ok": True, "user": {"id": 0, "name": name, "role": role},
                        "message": "Acceso libre (PC sin personal registrado)."}
            staff = self._waiters.list_waiters(only_active=True, role=role)
            if not staff and not self._waiters.list_waiters(only_active=True):
                # PC SIN personal registrado: acceso libre (compatibilidad).
                user_name = name or ("Cocina" if role == "cocina" else "Mesero")
                self._remember_device(source, role=role, name=user_name)
                if role == "mesero" and name:
                    with self._lock:
                        self._devices.setdefault(source, {})["waiter"] = name
                return {"ok": True, "user": {"id": 0, "name": user_name,
                                             "role": role},
                        "free_mode": True,
                        "message": "No hay personal registrado en la PC: "
                                   "acceso libre (modo compatibilidad)."}
            if not staff:
                return {"ok": False, "message":
                        f"No hay personal de {role} registrado en la PC "
                        f"(créalo en Ajustes → Personal)."}
            if not name:
                return {"ok": False, "message":
                        "Escribe tu nombre de usuario para entrar."}
            found = self._waiters.verify(name, pin, role=role)
            if found is None:
                other = self._waiters.verify(name, pin)
                if other is not None:
                    return {"ok": False, "message":
                            f"«{other['name']}» está registrado como "
                            f"{other['role']}, no como {role}."}
                if self._waiters.name_exists(name):
                    return {"ok": False, "message": "PIN incorrecto."}
                return {"ok": False, "message":
                        "Usuario no registrado en la PC "
                        "(dalo de alta en Ajustes → Personal)."}
            with self._lock:
                device = self._devices.setdefault(source, {})
                device["role"] = role
                device["name"] = found["name"]
                if role == "mesero":
                    device["waiter"] = found["name"]
            return {"ok": True,
                    "user": {"id": int(found["id"]), "name": found["name"],
                             "role": role},
                    "message": f"¡Bienvenido, {found['name']}!"}

        if action == "waiters" and self._waiters is not None:
            # Catálogo del personal para el login/selector de la APK.
            role = str(request.get("role") or "").strip().lower() or None
            if role not in (None, "mesero", "cocina"):
                role = None
            rows = self._waiters.list_waiters(only_active=True, role=role)
            return {"ok": True, "waiters": [
                {"id": w["id"], "name": w["name"],
                 "role": str(w.get("role") or "mesero"),
                 "needs_pin": bool(w.get("has_pin"))} for w in rows]}

        if action == "ping":
            from app.version import APP_VERSION  # noqa: PLC0415

            return {"ok": True, "app": "Restaurante Pro", "version": APP_VERSION,
                    "role": str(request.get("role") or "")}

        if action == "menu":
            products = []
            for row in self._catalog.list_products(search="", category_id=None,
                                                   only_available=True):
                products.append({
                    "id": row["id"], "name": row["name"],
                    "price": row["price"], "category": row.get("category_name", ""),
                })
            return {"ok": True, "products": products}

        if action == "categories":
            rows = self._catalog.category_options()
            return {"ok": True, "categories": rows}

        if action == "new_comanda":
            # IDENTIDAD DEL MESERO: waiter_id, o nombre (+PIN si lo tiene);
            # si el dispositivo se registró con mesero, se usa ese.
            waiter_id = 0
            try:
                waiter_id = int(request.get("waiter_id") or 0)
            except (TypeError, ValueError):
                waiter_id = 0
            waiter_name = str(request.get("waiter") or "").strip()
            waiter_pin = str(request.get("pin") or "")
            if self._waiters is not None:
                if waiter_id:
                    resolved = self._waiters.resolve_name(waiter_id)
                    if resolved:
                        waiter_name = resolved
                    else:
                        waiter_id = 0
                elif waiter_name:
                    found = self._waiters.verify(waiter_name, waiter_pin)
                    if found is not None:
                        waiter_name = found["name"]
                        waiter_id = int(found["id"])
                    elif waiter_pin:
                        return {"ok": False,
                                "message": "PIN del mesero incorrecto."}
                    elif self._waiters.list_waiters(only_active=True):
                        # nombre no coincide con ningún mesero activo:
                        # se acepta tal cual (texto libre, p.ej. desde PC)
                        pass
                else:
                    device = self._devices.get(source) or {}
                    if device.get("waiter"):
                        waiter_name = str(device["waiter"])
            # Cliente de fidelidad: la APK envía customer_id o
            # {"customer": {"name", "phone"}} y se registra en automático.
            customer_id = 0
            if self._customers is not None:
                raw_customer = request.get("customer")
                try:
                    customer_id = int(request.get("customer_id") or 0)
                except (TypeError, ValueError):
                    customer_id = 0
                if isinstance(raw_customer, dict):
                    name = str(raw_customer.get("name") or "").strip()
                    if name:
                        try:
                            registered = self._customers.register(
                                name, str(raw_customer.get("phone") or ""))
                            customer_id = int(registered["id"])
                        except Exception:
                            customer_id = 0
                elif customer_id:
                    try:
                        self._customers.get_customer(customer_id)
                    except Exception:
                        customer_id = 0
            payload = self._service.create_comanda(
                items=list(request.get("items") or []),
                waiter=waiter_name,
                table_name=str(request.get("table") or ""),
                note=str(request.get("note") or ""),
                device=source,
                customer_id=customer_id,
                waiter_id=waiter_id,
            )
            self.received_count += 1
            if self.on_new_comanda is not None:
                try:
                    self.on_new_comanda({
                        "folio": payload["folio"], "id": payload["id"],
                        "table": payload.get("table_name", ""),
                        "waiter": payload.get("waiter", ""),
                        "customer": payload.get("customer_name", "")})
                except Exception:
                    pass
            response = {"ok": True, "folio": payload["folio"],
                        "id": payload["id"],
                        "message": f"Comanda #{payload['folio']} recibida en cocina."}
            if payload.get("customer_name"):
                response["customer"] = {
                    "id": int(payload.get("customer_id") or 0),
                    "name": payload.get("customer_name", ""),
                    "points": int(payload.get("customer_points") or 0)}
            return response

        if action == "customers" and self._customers is not None:
            rows = self._customers.list_customers(
                search=str(request.get("search") or ""))
            return {"ok": True, "customers": [
                {"id": r["id"], "name": r["name"], "phone": r["phone"],
                 "points": int(r["points"] or 0)} for r in rows]}

        if action == "comandas":
            # Polling: APK cocina pide nuevas comandas con since_id y
            # exclude_delivered; mesero consulta sus comandas activas.
            status = str(request.get("status") or "") or None
            comandas = self._service.list_comandas(
                status=status, limit=80,
                since_id=int(request.get("since_id") or 0),
                exclude_delivered=bool(request.get("exclude_delivered")))
            return {"ok": True, "comandas": comandas}

        if action == "set_status":
            payload = self._service.set_status(
                int(request.get("id") or 0), str(request.get("status") or ""))
            return {"ok": True, "folio": payload["folio"],
                    "status": payload["status"],
                    "message": f"Comanda #{payload['folio']} → "
                               f"{payload['status_label']}."}

        if action == "tables":
            return {"ok": True,
                    "tables": self._service.list_tables(only_active=True)}

        if action == "add_table":
            row = self._service.add_table(
                str(request.get("name") or ""),
                seats=int(request.get("seats") or 4))
            return {"ok": True, "table": row,
                    "message": f"Mesa «{row['name']}» creada."}

        if action == "set_table":
            row = self._service.set_table(
                int(request.get("id") or 0),
                name=str(request.get("name") or "") or None,
                seats=request.get("seats"),
                active=request.get("active"))
            return {"ok": True, "table": row,
                    "message": f"Mesa «{row['name']}» actualizada."}

        return {"ok": False, "message": f"Acción desconocida: {action or '(vacía)'}"}


def lan_ips() -> list[str]:
    """IPv4 locales (Ethernet, WiFi, …) para mostrar en Ajustes.

    El servidor escucha en 0.0.0.0, así que la APK puede conectarse por
    CUALQUIER red disponible; aquí listamos todas las direcciones.
    """
    ips: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None,
                                       socket.AF_INET):
            ip = str(info[4][0])
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    try:
        primary = lan_ip()
    except Exception:
        primary = ""
    if primary and not primary.startswith("127.") and primary not in ips:
        ips.insert(0, primary)
    return ips or ["127.0.0.1"]


def lan_ip() -> str:
    """IP local (LAN) para mostrar en Ajustes; no abre conexiones."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))          # no envía paquetes (UDP)
        ip = sock.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        sock.close()
    return ip
