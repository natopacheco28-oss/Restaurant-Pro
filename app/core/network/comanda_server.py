"""Servidor LAN de comandas para meseros (pre-APK Android).

Un socket TCP simple con protocolo JSON una-línea-por-petición. El APK de
meseros se conecta a ESTE PC (IP de la red local + puerto configurado en
Ajustes → Cocina / Red) y puede:

    {"action": "ping"}                          → estado del servidor
    {"action": "login", "role": "mesero|cocina", "user": "Ana", "pin": "1234"}
                                                → inicia sesión el personal
                                                  dado de alta en la PC
    {"action": "waiters", "role": "…"}          → personal de alta (login APK)
    {"action": "menu"}                          → menú completo (productos,
                                                  categorías, image_id y
                                                  menu_version)
    {"action": "sync", "menu_version": "…"}     → ¿cambió el menú? Si cambió
                                                  devuelve el menú completo
    {"action": "image", "product_id": 5}        → miniatura JPEG en base64
    {"action": "images", "product_ids": [..]}   → varias miniaturas (máx. 30)
  APK Restaurant Pro Móvil 1.1:
    {"action": "product_image", "product_id": 12} → miniatura JPEG base64
    {"action": "user_status", "user_id": 42, "role": "mesero"}
                                                → ¿sigue registrado?
    {"action": "reset_user_data", "user_id": 42, "role": "mesero",
     "developer_pin": "…"}                      → borra SOLO sus datos propios
    {"action": "new_comanda", …}                → envía una comanda (mesero)
    {"action": "comandas", "status": "…"}       → lista comandas (cocina lee
                                                  las órdenes con polling)

Respuesta: una línea JSON con {"ok": true|false, …}. Si se configura un
PIN (Ajustes → Cocina / Red), toda petición debe incluir "token": el PIN.

Límite: cada respuesta debe caber en 64 KiB (límite de la APK 1.1); las
listas grandes se compactan quitando campos redundantes.

Sesión: tras el `login`, la APK envía "user_id" (y "role") en cada
petición. Si ese usuario fue ELIMINADO o desactivado en la PC, la respuesta
es {"ok": false, "session_revoked": true}: la APK debe cerrar sesión y
borrar su historial local. Protocolo completo: docs/PROTOCOLO_APK.md.
"""
from __future__ import annotations

import json
import socket
import threading
from typing import Any, Optional

MAX_MESSAGE = 64 * 1024
MAX_RESPONSE = 64 * 1024        # límite de respuesta de la APK 1.1 (con "\n")
PROTOCOL_VERSION = 2

# Acciones que NO exigen una sesión vigente: se usan antes del login o
# responden ellas mismas sobre el estado del usuario (user_status,
# reset_user_data validan su propio user_id).
_SESSIONLESS = {"ping", "login", "waiters", "register_device",
                "user_status", "reset_user_data"}

# Comandas: con since_id=0 y exclude_delivered (foto completa de cocina) se
# devuelven TODAS las activas; el modo incremental conserva su límite.
INCREMENTAL_LIMIT = 80
SNAPSHOT_LIMIT = 5000
# Campos que se omiten (en este orden) si la respuesta pasa de 64 KiB.
_COMANDA_OPTIONAL = ("items_text", "device", "customer_phone",
                     "customer_points", "kitchen_user", "kitchen_id",
                     "created_by_role", "created_by_id", "customer_id",
                     "updated_at")
_PRODUCT_OPTIONAL = ("image_id", "category_id")

# Restablecer datos de usuario: bloqueo tras PIN de desarrollador erróneo.
DEV_PIN_MAX_FAILS = 5
DEV_PIN_LOCK_SECONDS = 60


def response_size(payload: dict) -> int:
    """Bytes exactos que ocupa la respuesta en la red (JSON + "\n")."""
    return len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) + 1


# Puertos: el guardado (5510 por defecto) y, si otro programa lo ocupa,
# estos en orden. NUNCA aleatorios ni < 1024: la APK busca 5510, el puerto
# anunciado por mDNS y el «Puerto adicional» que escriba el usuario.
DEFAULT_PORT = 5510
FALLBACK_PORTS = (5510, 5511, 5512, 5513, 5514, 5515)
OWN_INSTANCE_MESSAGE = "Restaurant Pro ya está abierto en esta PC"


def candidate_ports(preferred: int) -> list[int]:
    """Puerto preferido y luego 5510–5515 en orden (sin repetir)."""
    out: list[int] = []
    try:
        preferred = int(preferred)
    except (TypeError, ValueError):
        preferred = DEFAULT_PORT
    if 1024 <= preferred <= 65535:
        out.append(preferred)
    for port in FALLBACK_PORTS:
        if port not in out:
            out.append(port)
    return out


def port_notice(preferred: int, used: int) -> str:
    """Aviso (texto fijo) cuando se usa un puerto alterno."""
    return (f"El puerto {preferred} está ocupado por otro programa. Restaurant Pro "
            f"usa el {used}. Los teléfonos lo encuentran solos; si no aparece, "
            f"escribe {used} en 'Puerto adicional' del teléfono.")


def describe_bind_error(exc: OSError) -> str:
    code = getattr(exc, "winerror", None) or getattr(exc, "errno", None)
    if code in (10048, 98, 48):
        return f"ocupado por otro programa (error {code})"
    if code in (10013, 13):
        return f"acceso denegado/reservado por Windows (error {code})"
    return f"{exc}"


def probe_restaurant_pro(port: int, token: str = "", timeout: float = 0.8) -> bool:
    """¿Quien ocupa 127.0.0.1:<port> es otra copia de Restaurant Pro?

    Envía un «ping» del protocolo. Es Restaurant Pro si responde
    app="Restaurante Pro", o «PIN incorrecto.» (otra copia con PIN de red).
    """
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout) as sock:
            sock.settimeout(timeout)
            request = {"action": "ping"}
            if token:
                request["token"] = token
            sock.sendall((json.dumps(request) + "\n").encode("utf-8"))
            data = b""
            while b"\n" not in data and len(data) < 4096:
                chunk = sock.recv(1024)
                if not chunk:
                    break
                data += chunk
    except OSError:
        return False
    try:
        reply = json.loads(data.split(b"\n")[0].decode("utf-8", errors="replace"))
    except (ValueError, json.JSONDecodeError):
        return False
    if not isinstance(reply, dict):
        return False
    return reply.get("app") == "Restaurante Pro" or (
        reply.get("ok") is False and reply.get("message") == "PIN incorrecto.")


def bring_other_window_to_front() -> bool:  # pragma: no cover - solo Windows
    """Trae al frente la ventana de la otra copia (si Windows lo permite)."""
    import os
    import sys

    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        me = os.getpid()
        found: list[int] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def _enum(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == me:
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if buf.value.startswith(("Restaurant Pro —", "Restaurante Pro —")):
                found.append(hwnd)
                return False
            return True

        user32.EnumWindows(_enum, 0)
        if not found:
            return False
        user32.ShowWindow(found[0], 9)          # SW_RESTORE
        return bool(user32.SetForegroundWindow(found[0]))
    except Exception:  # noqa: BLE001
        return False


class ComandaServer:
    """Servidor TCP en hilo propio; emite `bus.comandasChanged` al recibir."""

    def __init__(self, comanda_service: Any, catalog_service: Any,
                 bus: Any, settings: Any,
                 customer_service: Any = None,
                 waiter_service: Any = None,
                 menu_sync: Any = None,
                 advertiser: Any = None,
                 broadcast: Any = None) -> None:
        self._service = comanda_service
        self._catalog = catalog_service
        self._bus = bus
        self._settings = settings
        self._customers = customer_service  # puntos de fidelidad (opcional)
        self._waiters = waiter_service      # meseros con PIN (opcional)
        self._menu_sync = menu_sync         # menú versionado + miniaturas
        self._server: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = threading.Event()
        self._lock = threading.Lock()
        self.received_count = 0
        # Puerto realmente abierto (0 = detenido); puede ser un alterno
        # 5511–5515 si otro programa ocupa el guardado (no se guarda).
        self._active_port = 0
        self.port_notice = ""          # aviso de puerto alterno
        self.start_error = ""          # por qué no arrancó (texto para la UI)
        self.other_instance = False    # otra copia ya atiende en esta PC
        # IP REAL de ESTA PC a la que ya se conectó una APK (prioridad 1).
        # Se guarda en comandas.verified_ip; al iniciar se borra si es de un
        # adaptador virtual (ver netinfo.clean_saved_verified).
        try:
            from app.core.network import netinfo  # noqa: PLC0415

            netinfo.clean_saved_verified(settings)
        except Exception:  # noqa: BLE001
            pass
        # Dispositivos APK conectados: ip → {role, name, last_seen}
        self._devices: dict[str, dict] = {}
        # Hook opcional: la PC notifica en vivo cada comanda nueva
        self.on_new_comanda = None
        # Intentos fallidos de PIN de desarrollador: ip → (fallos, hasta)
        self._dev_pin_fails: dict[str, tuple[int, float]] = {}
        # Detección automática (mDNS/DNS-SD): solo un anuncio en la red; el
        # protocolo TCP no cambia y la conexión manual sigue igual.
        if advertiser is None:
            try:
                from app.core.network.discovery import ServiceAdvertiser  # noqa: PLC0415

                advertiser = ServiceAdvertiser(settings)
            except Exception:  # noqa: BLE001 — sin anuncio, el servidor sigue
                advertiser = None
        self.advertiser = advertiser
        # Respaldo de mDNS: responde búsquedas por broadcast UDP (pasa entre
        # Ethernet y WiFi aunque el router filtre el multicast).
        if broadcast is None:
            try:
                from app.core.network.broadcast import BroadcastResponder  # noqa: PLC0415

                broadcast = BroadcastResponder(settings, tcp_port=lambda: self.port)
            except Exception:  # noqa: BLE001
                broadcast = None
        self.broadcast = broadcast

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
    def preferred_port(self) -> int:
        """Puerto guardado en Configuración (5510 por defecto)."""
        try:
            port = int(self._settings.get("comandas.port", DEFAULT_PORT) or DEFAULT_PORT)
        except (TypeError, ValueError):
            return DEFAULT_PORT
        return port if 1024 <= port <= 65535 else DEFAULT_PORT

    @property
    def port(self) -> int:
        """Puerto en uso (el alterno si hubo que usarlo) o el guardado."""
        return self._active_port or self.preferred_port

    @property
    def confirmed_ip(self) -> str:
        try:
            from app.core.network import netinfo  # noqa: PLC0415

            return netinfo.verified_ip()
        except Exception:  # noqa: BLE001
            return ""

    def _remember_verified_ip(self, local_ip: str) -> None:
        """Una APK se conectó a esta IP: si es REAL, pasa a ser la principal."""
        try:
            from app.core.network import netinfo  # noqa: PLC0415

            if local_ip == netinfo.verified_ip() or not netinfo.is_real_ip(local_ip):
                return
            netinfo.set_verified_ip(local_ip)
            self._settings.set("comandas.verified_ip", local_ip)
            from app.application import log  # noqa: PLC0415

            log.info("Red: una APK se conectó a %s; queda como IP principal.", local_ip)
            if self.advertiser is not None:
                self.advertiser.refresh()       # mDNS: esta IP primero
        except Exception:  # noqa: BLE001
            pass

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
        from app.application import log  # noqa: PLC0415

        with self._lock:
            if self._running.is_set():
                return True
            preferred = self.preferred_port
            self.port_notice = self.start_error = ""
            self.other_instance = False
            server = None
            tried: list[str] = []
            for port in candidate_ports(preferred):
                try:
                    server = self._bind(port)
                    break
                except OSError as exc:
                    tried.append(f"{port}: {describe_bind_error(exc)}")
                    log.warning("Comandas: puerto %s no disponible — %s", port,
                                describe_bind_error(exc))
                    if probe_restaurant_pro(port, self._token()):
                        # La otra copia ya atiende a los teléfonos: no se abre
                        # un segundo servidor (se pelearían las comandas).
                        self.other_instance = True
                        self.start_error = OWN_INSTANCE_MESSAGE
                        log.warning("Comandas: %s (puerto %s); no se abre un segundo "
                                    "servidor.", OWN_INSTANCE_MESSAGE, port)
                        bring_other_window_to_front()
                        return False
            if server is None:
                ports = ", ".join(str(p) for p in candidate_ports(preferred))
                self.start_error = (f"No se pudo abrir ningún puerto para los teléfonos "
                                    f"({ports}): todos están ocupados o bloqueados. "
                                    "Cierra el otro programa o elige otro puerto en "
                                    "Configuración.")
                log.error("Comandas: %s Detalle: %s", self.start_error, "; ".join(tried))
                return False
            self._active_port = port
            if port != preferred:
                self.port_notice = port_notice(preferred, port)
                log.warning("Comandas: %s", self.port_notice)
            self._server = server
            self._running.set()
            self._thread = threading.Thread(
                target=self._accept_loop, name="ComandaServer", daemon=True)
            self._thread.start()

            log.info("Servidor de comandas escuchando en 0.0.0.0:%s", self.port)
            # Anunciar SOLO cuando ya escucha (el anuncio corre en su propio
            # hilo y nunca impide que el servidor funcione).
            self._advertise()
            return True

    @staticmethod
    def _bind(port: int) -> socket.socket:
        """Abre 0.0.0.0:<port> en exclusiva (nunca bind(0))."""
        if not 1024 <= int(port) <= 65535:
            raise OSError(f"puerto {port} fuera de rango")
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                # Windows: con SO_REUSEADDR una SEGUNDA copia del programa
                # podía abrir el mismo puerto y quedarse con las conexiones
                # de la APK. Exclusivo = la segunda falla.
                server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(("0.0.0.0", int(port)))
            server.listen(8)
            server.settimeout(1.0)
        except OSError:
            server.close()
            raise
        return server

    def _advertise(self) -> None:
        try:
            if self.advertiser is not None:
                self.advertiser.publish(self.port)
        except Exception as exc:  # noqa: BLE001
            from app.application import log  # noqa: PLC0415

            log.warning("mDNS: no se pudo iniciar el anuncio: %s", exc)
        try:
            if self.broadcast is not None:
                self.broadcast.stop()           # aplica cambios de ajustes
                self.broadcast.start()
        except Exception as exc:  # noqa: BLE001
            from app.application import log  # noqa: PLC0415

            log.warning("Broadcast: no se pudo iniciar: %s", exc)

    def broadcast_status(self) -> dict:
        try:
            if self.broadcast is not None:
                return self.broadcast.status()
        except Exception as exc:  # noqa: BLE001
            return {"state": "error", "message": str(exc), "port": 0}
        return {"state": "unavailable", "message": "", "port": 0}

    def discovery_status(self) -> dict:
        """Estado de la detección automática para la interfaz."""
        try:
            return self.advertiser.status() if self.advertiser is not None else \
                {"state": "unavailable", "message": "Sin detección automática.",
                 "name": "", "port": 0, "addresses": []}
        except Exception as exc:  # noqa: BLE001
            return {"state": "error", "message": str(exc), "name": "", "port": 0,
                    "addresses": []}

    def shutdown(self) -> None:
        """Cierre del programa: retira el anuncio y detiene el servidor."""
        self.stop()
        try:
            if self.advertiser is not None:
                self.advertiser.shutdown()
        except Exception:
            pass

    def stop(self) -> None:
        # Primero se retira el anuncio (los teléfonos dejan de ver esta PC)
        try:
            if self.advertiser is not None:
                self.advertiser.withdraw()
        except Exception:
            pass
        try:
            if self.broadcast is not None:
                self.broadcast.stop()
        except Exception:
            pass
        with self._lock:
            self._running.clear()
            server, self._server = self._server, None
            self._active_port = 0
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
            try:
                local_ip = str(client.getsockname()[0])
                if is_lan_candidate(local_ip) and local_ip != str(addr[0]):
                    self._remember_verified_ip(local_ip)
            except OSError:
                pass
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
            if response_size(response) > MAX_RESPONSE:
                try:
                    from app.application import log  # noqa: PLC0415

                    log.warning("Respuesta de «%s» supera 64 KiB (%s bytes).",
                                request.get("action"), response_size(response))
                except Exception:
                    pass
            client.sendall(
                (json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8"))
        except (ValueError, json.JSONDecodeError) as exc:
            self._safe_send(client, {"ok": False, "message": f"Petición inválida: {exc}"})
        except OSError:
            pass
        except Exception as exc:  # noqa: BLE001 — nunca tumbamos el servidor
            self._safe_send(client, {"ok": False, "message": f"Error interno: {exc}"})
        finally:
            self._close_gracefully(client)

    @staticmethod
    def _close_gracefully(client: socket.socket, wait: float = 1.5) -> None:
        """Cierra dejando que el TELÉFONO cierre primero.

        Quien cierra primero queda en TIME_WAIT (~2 min). Si lo hacía la PC,
        con SO_EXCLUSIVEADDRUSE Windows no dejaba volver a abrir el 5510 al
        reiniciar el servidor (y se usaba un puerto alterno sin necesidad).
        La respuesta ya se envió completa; el protocolo no cambia.
        """
        import time as _time  # noqa: PLC0415

        try:
            client.shutdown(socket.SHUT_WR)
            client.settimeout(wait)
            deadline = _time.monotonic() + wait
            while _time.monotonic() < deadline and client.recv(1024):
                pass
        except OSError:
            pass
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
        """Dispositivos APK vistos en los últimos 2 minutos (refresco 120 s)."""
        import time

        now = time.time()
        with self._lock:
            rows = [
                {"ip": ip, "role": d["role"], "name": d["name"],
                 "last_seen": d["last_seen"]}
                for ip, d in self._devices.items()
                if now - d["last_seen"] < 120
            ]
        rows.sort(key=lambda d: d["name"])
        return rows

    def _remember_device(self, source: str, role: str = "", name: str = "") -> None:
        import time

        if not source:
            return
        with self._lock:
            # Actualiza EN SITIO: conserva lo guardado al iniciar sesión
            # (waiter, user_id). Antes se reconstruía el dict y se perdían.
            known = self._devices.setdefault(source, {})
            known["role"] = role or known.get("role", "")
            known["name"] = name or known.get("name", "")
            known["last_seen"] = time.time()

    @property
    def menu_sync(self):
        """Sincronizador del menú (se crea al primer uso)."""
        if self._menu_sync is None:
            from app.core.network.menu_sync import MenuSync  # noqa: PLC0415

            self._menu_sync = MenuSync(self._catalog.db)
        return self._menu_sync

    def _menu_version(self) -> str:
        try:
            return self.menu_sync.menu_version()
        except Exception:
            return ""

    def _session_revoked(self, request: dict) -> Optional[str]:
        """Motivo si el `user_id` de la petición ya no existe/está inactivo."""
        if self._waiters is None:
            return None
        try:
            user_id = int(request.get("user_id") or 0)
        except (TypeError, ValueError):
            return None
        if user_id <= 0:
            return None
        row = self._waiters.db.one(
            "SELECT active FROM waiters WHERE id = ?", (user_id,))
        if row is None:
            return "Tu usuario fue eliminado en la PC."
        if not int(row["active"] or 0):
            return "Tu usuario fue desactivado en la PC."
        return None

    # ------------------------------------------------------------------
    # Límite de 64 KiB por respuesta (APK 1.1)
    # ------------------------------------------------------------------

    @staticmethod
    def _fit_comandas(response: dict) -> dict:
        """Compacta la lista de comandas para que quepa en 64 KiB.

        Nunca recorta la lista (cocina retiraría comandas reales): si ni
        quitando campos redundantes cabe, responde ok:false.
        """
        if response_size(response) <= MAX_RESPONSE:
            return response
        for key in _COMANDA_OPTIONAL:
            for comanda in response["comandas"]:
                comanda.pop(key, None)
            response["compact"] = True
            if response_size(response) <= MAX_RESPONSE:
                return response
        return {"ok": False,
                "message": "Hay demasiadas comandas activas para una sola "
                           "respuesta (límite 64 KiB). Entrega o cancela "
                           "comandas en la PC."}

    @staticmethod
    def _fit_menu(response: dict) -> dict:
        """Compacta el menú para que quepa en 64 KiB sin perder productos."""
        if response_size(response) <= MAX_RESPONSE:
            return response
        response.pop("categories", None)
        for key in _PRODUCT_OPTIONAL:
            if response_size(response) <= MAX_RESPONSE:
                break
            for product in response["products"]:
                product.pop(key, None)
        if response_size(response) <= MAX_RESPONSE:
            response["compact"] = True
            return response
        return {"ok": False,
                "message": "El menú es demasiado grande para enviarlo a la "
                           "APK (límite 64 KiB). Oculta productos que no "
                           "uses o acorta sus nombres."}

    # ------------------------------------------------------------------
    # Usuarios (APK 1.1): estado, propietario y restablecimiento
    # ------------------------------------------------------------------

    @staticmethod
    def _int(value: Any) -> Optional[int]:
        try:
            if isinstance(value, bool):
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    def _comanda_creator(self, request: dict, source: str,
                         waiter_id: int,
                         waiter_name: str = "") -> tuple[int, str]:
        """Usuario AUTENTICADO que crea la comanda (propietario).

        Prioridad: `user_id` de la sesión de la APK → mesero identificado
        en la propia comanda (waiter_id válido o nombre + PIN) → usuario que
        inició sesión desde este dispositivo, SOLO si la comanda no nombra
        a otro mesero. Texto libre sin coincidencia (o la PC) → sin
        propietario.
        """
        if self._waiters is None:
            return 0, ""
        device = self._devices.get(source) or {}
        role = str(request.get("role") or device.get("role") or "")
        uid = self._int(request.get("user_id")) or 0
        if uid > 0:
            row = self._waiters.db.one(
                "SELECT id, role FROM waiters WHERE id = ? AND active = 1",
                (uid,))
            if row is not None and (not role or row["role"] == role):
                return int(row["id"]), str(row["role"] or "")
        candidates = [waiter_id]
        from app.core.services.waiter_service import norm_name  # noqa: PLC0415

        if not waiter_id and (not waiter_name or norm_name(waiter_name)
                              == norm_name(str(device.get("name") or ""))):
            candidates.append(self._int(device.get("user_id")) or 0)
        for candidate in candidates:
            if candidate and candidate > 0:
                row = self._waiters.db.one(
                    "SELECT id, role FROM waiters WHERE id = ? AND active = 1",
                    (int(candidate),))
                if row is not None:
                    return int(row["id"]), str(row["role"] or "")
        return 0, ""

    def _user_status(self, request: dict) -> dict:
        """¿El usuario (id + rol) sigue registrado en la PC?

        Solo `registered: false` explícito significa «eliminado». El usuario
        genérico del modo libre (id 0) está registrado mientras la PC no
        tenga personal dado de alta.
        """
        role = str(request.get("role") or "").strip()
        user_id = self._int(request.get("user_id"))
        if user_id is None or user_id < 0:
            return {"ok": False, "message": "user_id inválido."}
        if role not in ("mesero", "cocina"):
            return {"ok": False,
                    "message": "Rol inválido (usa «mesero» o «cocina»)."}
        if self._waiters is None:
            registered, active = True, True
        elif user_id == 0:
            registered = not self._waiters.list_waiters(only_active=True)
            active = registered
        else:
            found = self._waiters.get_registered(user_id, role)
            registered = found is not None
            active = bool(found and int(found.get("active") or 0))
        return {"ok": True, "user_id": user_id, "role": role,
                "registered": bool(registered), "active": bool(active)}

    def _dev_pin_locked(self, source: str) -> float:
        import time

        fails, until = self._dev_pin_fails.get(source, (0, 0.0))
        return max(until - time.time(), 0.0)

    def _dev_pin_failed(self, source: str) -> None:
        import time

        with self._lock:
            fails, _ = self._dev_pin_fails.get(source, (0, 0.0))
            fails += 1
            until = (time.time() + DEV_PIN_LOCK_SECONDS
                     if fails >= DEV_PIN_MAX_FAILS else 0.0)
            self._dev_pin_fails[source] = (
                0 if until else fails, until)

    def _reset_user_data(self, request: dict, source: str) -> dict:
        """Borra SOLO los datos propios del usuario (la cuenta se conserva).

        Validación: token (ya hecha), PIN de desarrollador, user_id ≠ 0 y
        par (id, rol) registrado. Idempotente: reintentar tras perder la
        respuesta vuelve a responder ok sin tocar datos de otros.
        """
        if self._waiters is None:
            return {"ok": False, "message": "Personal no disponible en la PC."}
        user_id = self._int(request.get("user_id"))
        role = str(request.get("role") or "").strip()
        if user_id is None or user_id < 0:
            return {"ok": False, "message": "user_id inválido."}
        if user_id == 0:
            return {"ok": False,
                    "message": "El usuario genérico del modo libre "
                               "(user_id 0) no se puede restablecer."}
        if role not in ("mesero", "cocina"):
            return {"ok": False,
                    "message": "Rol inválido (usa «mesero» o «cocina»)."}
        wait = self._dev_pin_locked(source)
        if wait > 0:
            return {"ok": False,
                    "message": f"Demasiados intentos con PIN incorrecto. "
                               f"Espera {int(wait) + 1} s."}
        from app.core.licensing import MASTER_HASH  # noqa: PLC0415
        from app.core.security import verify_password  # noqa: PLC0415

        pin = str(request.get("developer_pin") or "")
        if not pin or not verify_password(pin, MASTER_HASH):
            self._dev_pin_failed(source)
            return {"ok": False, "message": "PIN de desarrollador incorrecto."}
        with self._lock:
            self._dev_pin_fails.pop(source, None)
        try:
            result = self._waiters.reset_user_data(user_id, role)
        except Exception as exc:  # WaiterError u error de BD (rollback)
            return {"ok": False, "message": str(exc)}
        # Respuesta SOLO tras confirmar la transacción.
        return {"ok": True, "deleted": True, "user_id": user_id,
                "role": role, "deleted_count": int(result["deleted_count"]),
                "message": "Datos eliminados correctamente."}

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

        if action not in _SESSIONLESS:
            reason = self._session_revoked(request)
            if reason:
                with self._lock:
                    self._devices.pop(source, None)
                return {"ok": False, "session_revoked": True,
                        "message": reason + " Inicia sesión de nuevo."}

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
                        "menu_version": self._menu_version(),
                        "protocol": PROTOCOL_VERSION,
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
                device["user_id"] = int(found["id"])
                if role == "mesero":
                    device["waiter"] = found["name"]
            return {"ok": True,
                    "user": {"id": int(found["id"]), "name": found["name"],
                             "role": role},
                    "menu_version": self._menu_version(),
                    "protocol": PROTOCOL_VERSION,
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
                    "role": str(request.get("role") or ""),
                    "protocol": PROTOCOL_VERSION,
                    "menu_version": self._menu_version()}

        if action == "menu":
            # Menú completo: productos (con image_id para las miniaturas),
            # categorías y la huella `menu_version`.
            menu = self.menu_sync.build_menu()
            return self._fit_menu({"ok": True, **menu})

        if action == "sync":
            # La APK lo pide al abrir/iniciar sesión y cuando detecta otra
            # `menu_version`: si no cambió, respuesta mínima.
            menu = self.menu_sync.build_menu()
            known = str(request.get("menu_version") or "")
            if known and known == menu["menu_version"]:
                return {"ok": True, "changed": False,
                        "menu_version": menu["menu_version"]}
            return self._fit_menu({"ok": True, "changed": True, **menu})

        if action == "product_image":
            # APK 1.1: miniatura JPEG ≤ 512 px, ≤ 56 000 caracteres base64.
            return self.menu_sync.product_image_payload(
                request.get("product_id"))

        if action == "user_status":
            return self._user_status(request)

        if action == "reset_user_data":
            return self._reset_user_data(request, source)

        if action == "image":
            return self.menu_sync.image_payload(
                int(request.get("product_id") or 0), request.get("size"))

        if action == "images":
            return self.menu_sync.images_payload(
                list(request.get("product_ids") or []), request.get("size"))

        if action == "categories":
            # (Antes llamaba a category_options(), que solo existe en el
            # controlador de QML: la acción respondía «Error interno».)
            rows = [{"id": int(c["id"]), "name": str(c["name"]),
                     "sort": int(c.get("sort") or 0)}
                    for c in self._catalog.list_categories()]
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
            creator_id, creator_role = self._comanda_creator(
                request, source, waiter_id, waiter_name)
            payload = self._service.create_comanda(
                items=list(request.get("items") or []),
                waiter=waiter_name,
                table_name=str(request.get("table") or ""),
                note=str(request.get("note") or ""),
                device=source,
                customer_id=customer_id,
                waiter_id=waiter_id,
                created_by_id=creator_id,
                created_by_role=creator_role,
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
            response = {"ok": True, "customers": [
                {"id": r["id"], "name": r["name"], "phone": r["phone"],
                 "points": int(r["points"] or 0)} for r in rows]}
            while (response_size(response) > MAX_RESPONSE
                   and response["customers"]):
                # Lista de búsqueda: se recorta y se avisa (no es un estado)
                keep = max(len(response["customers"]) * 3 // 4, 0)
                response["customers"] = response["customers"][:keep]
                response["truncated"] = True
            return response

        if action == "comandas":
            # Polling: APK cocina pide nuevas comandas con since_id y
            # exclude_delivered; mesero consulta sus comandas activas.
            status = str(request.get("status") or "") or None
            try:
                since_id = int(request.get("since_id") or 0)
            except (TypeError, ValueError):
                since_id = 0
            exclude_delivered = bool(request.get("exclude_delivered"))
            # Foto completa de cocina (since_id=0 + exclude_delivered): TODAS
            # las activas con su estado actual, para que la APK retire las
            # borradas y refleje cambios de otros dispositivos.
            snapshot = since_id <= 0 and exclude_delivered
            comandas = self._service.list_comandas(
                status=status,
                limit=SNAPSHOT_LIMIT if snapshot else INCREMENTAL_LIMIT,
                since_id=since_id,
                exclude_delivered=exclude_delivered)
            response = {"ok": True, "comandas": comandas,
                        "menu_version": self._menu_version()}
            if snapshot:
                response["full"] = True
                response["count"] = len(comandas)
            return self._fit_comandas(response)

        if action == "set_status":
            # Historial de COCINA: queda registrado quién la avanzó.
            device = self._devices.get(source) or {}
            role = str(request.get("role") or device.get("role") or "")
            kitchen_id, kitchen_user = 0, ""
            if role == "cocina":
                try:
                    kitchen_id = int(request.get("user_id") or 0)
                except (TypeError, ValueError):
                    kitchen_id = 0
                kitchen_user = str(request.get("user")
                                   or device.get("name") or "")
            payload = self._service.set_status(
                int(request.get("id") or 0), str(request.get("status") or ""),
                kitchen_id=kitchen_id, kitchen_user=kitchen_user)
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


def is_lan_candidate(ip: str) -> bool:
    """IPv4 privada RFC 1918 utilizable por los teléfonos (sin 127.x,
    169.254.x, 0.0.0.0, 100.64.x ni públicas)."""
    from app.core.network.netinfo import ip_discard_reason  # noqa: PLC0415

    return not ip_discard_reason(ip)


def best_lan_ip(confirmed: str = "") -> str:
    """LA IP que debe usar la APK: la principal de real_ipv4_addresses().

    «» si la PC no está en ninguna red local real (nunca 127.0.0.1 ni una
    IP de un adaptador virtual).
    """
    from app.core.network import netinfo  # noqa: PLC0415

    real = netinfo.real_ipv4_addresses(confirmed or None)
    return real[0].ip if real else ""


def lan_ips() -> list[str]:
    """IPv4 REALES de esta PC (Ethernet, WiFi…), la principal primero."""
    from app.core.network import netinfo  # noqa: PLC0415

    return [a.ip for a in netinfo.real_ipv4_addresses()]


def lan_ip() -> str:
    """Compatibilidad: igual que best_lan_ip()."""
    return best_lan_ip()
