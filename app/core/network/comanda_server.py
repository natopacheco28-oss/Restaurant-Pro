"""Servidor LAN de comandas para meseros (pre-APK Android).

Un socket TCP simple con protocolo JSON una-línea-por-petición. El APK de
meseros se conecta a ESTE PC (IP de la red local + puerto configurado en
Ajustes → Cocina / Red) y puede:

    {"action": "ping"}                          → estado del servidor
    {"action": "menu"}                          → productos disponibles
    {"action": "new_comanda", …}                → envía una comanda
    {"action": "comandas", "status": "…"}       → lista comandas (estado)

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
                 bus: Any, settings: Any) -> None:
        self._service = comanda_service
        self._catalog = catalog_service
        self._bus = bus
        self._settings = settings
        self._server: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = threading.Event()
        self._lock = threading.Lock()
        self.received_count = 0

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

    def handle(self, request: dict, source: str = "") -> dict:
        """Procesa una petición del protocolo (útil también para tests)."""
        action = str(request.get("action") or "")
        token = str(request.get("token") or "").strip()
        expected = self._token()
        if expected and token != expected:
            return {"ok": False, "message": "PIN incorrecto."}

        if action == "ping":
            from app.version import APP_VERSION  # noqa: PLC0415

            return {"ok": True, "app": "Restaurante Pro", "version": APP_VERSION}

        if action == "menu":
            products = []
            for row in self._catalog.list_products(search="", category_id=None,
                                                   only_available=True):
                products.append({
                    "id": row["id"], "name": row["name"],
                    "price": row["price"], "category": row.get("category_name", ""),
                })
            return {"ok": True, "products": products}

        if action == "new_comanda":
            payload = self._service.create_comanda(
                items=list(request.get("items") or []),
                waiter=str(request.get("waiter") or ""),
                table_name=str(request.get("table") or ""),
                note=str(request.get("note") or ""),
                device=source,
            )
            self.received_count += 1
            return {"ok": True, "folio": payload["folio"], "id": payload["id"],
                    "message": f"Comanda #{payload['folio']} recibida en cocina."}

        if action == "comandas":
            status = str(request.get("status") or "") or None
            comandas = self._service.list_comandas(status=status, limit=50)
            return {"ok": True, "comandas": comandas}

        return {"ok": False, "message": f"Acción desconocida: {action or '(vacía)'}"}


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
