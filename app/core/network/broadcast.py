"""Detección por BROADCAST UDP (respaldo de mDNS).

Muchos routers domésticos NO pasan multicast (mDNS, 224.0.0.251) entre el
puerto Ethernet y el WiFi, así que una PC conectada por cable no aparece en
la APK aunque esté en la misma red. El broadcast (255.255.255.255 o el de
la subred) sí pasa siempre: el router lo necesita para ARP/DHCP.

Funcionamiento (solo descubrimiento, el protocolo TCP no cambia):

    APK → broadcast UDP al puerto 5510:
        {"action": "discover", "app": "restaurant-pro"}
        (también se acepta el texto plano RESTAURANT_PRO_DISCOVER)
    PC  → responde por UDP directo a la IP:puerto de origen:
        {"app": "restaurant-pro", "protocol": 2,
         "name": "Restaurant Pro - Caja", "port": 5510,
         "ip": "192.168.1.40",            ← IP de la PC en la red del teléfono
         "ips": ["192.168.1.40", "192.168.1.77"]}

La APK debe usar la IP de ORIGEN del datagrama de respuesta (es la que
seguro llega) y verificar con {"action":"ping"} por TCP antes de usarla.
Igual que mDNS, esto NO autentica a la PC ni contiene secretos: el inicio
de sesión con usuario y PIN sigue igual.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import threading
import time
from typing import Any, Callable, Optional

DISCOVERY_PORT = 5510
MAX_REQUEST = 512
TEXT_REQUEST = b"RESTAURANT_PRO_DISCOVER"
RATE_WINDOW = 5.0           # segundos
RATE_MAX = 10               # respuestas por IP de origen en la ventana


def _log() -> Any:
    try:
        from app.application import log  # noqa: PLC0415

        return log
    except Exception:  # noqa: BLE001
        import logging

        return logging.getLogger("restpro.broadcast")


def is_request(data: bytes) -> bool:
    """¿El datagrama es una petición de descubrimiento válida?"""
    if not data or len(data) > MAX_REQUEST:
        return False
    text = data.strip()
    if text == TEXT_REQUEST:
        return True
    try:
        obj = json.loads(text.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return False
    if not isinstance(obj, dict) or obj.get("action") != "discover":
        return False
    app = obj.get("app")
    return app in (None, "", "restaurant-pro")


def allowed_source(ip: str) -> bool:
    """Solo se responde a la red local (privada) o a esta misma PC."""
    try:
        addr = ipaddress.IPv4Address(str(ip))
    except ValueError:
        return False
    if addr.is_loopback:
        return True
    return (addr.is_private and not addr.is_link_local and not addr.is_unspecified
            and not addr.is_multicast and not addr.is_reserved)


def local_ip_towards(remote_ip: str) -> str:
    """IP de esta PC por la que sale el tráfico hacia `remote_ip`."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((str(remote_ip), 9))       # UDP: no envía nada
        return str(sock.getsockname()[0])
    except OSError:
        return ""
    finally:
        sock.close()


def bind_exclusive(sock: socket.socket) -> None:
    """En Windows, SO_REUSEADDR deja que OTRO programa robe el puerto; con
    SO_EXCLUSIVEADDRUSE una segunda copia de Restaurant Pro falla al abrirlo
    en vez de quedarse con las conexiones de la APK."""
    exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
    if exclusive is not None:
        sock.setsockopt(socket.SOL_SOCKET, exclusive, 1)


class BroadcastResponder:
    """Responde a las búsquedas por broadcast de la APK (hilo propio).

    API (segura, nunca lanza): start(), stop(), status().
    """

    def __init__(self, settings: Any = None,
                 tcp_port: Optional[Callable[[], int]] = None,
                 name: Optional[Callable[[], str]] = None,
                 addresses: Optional[Callable[[], list[str]]] = None,
                 udp_port: int = DISCOVERY_PORT,
                 bind_host: str = "0.0.0.0",
                 force_enabled: bool = False) -> None:
        self._settings = settings
        self._tcp_port = tcp_port or (lambda: 5510)
        self._name = name
        self._addresses = addresses
        self.udp_port = int(udp_port)
        self._bind_host = bind_host
        self._force = force_enabled
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._running = threading.Event()
        self._lock = threading.Lock()
        self._hits: dict[str, list[float]] = {}
        self.replies = 0
        self._status = {"state": "off", "message": "Búsqueda por broadcast detenida.",
                        "port": self.udp_port}

    # ---------------- configuración ----------------
    def enabled(self) -> bool:
        if self._force:
            return True
        if os.environ.get("RESTPRO_NO_MDNS") == "1":
            return False
        try:
            return bool(self._settings.get("comandas.discovery", True)) \
                if self._settings is not None else True
        except Exception:  # noqa: BLE001
            return True

    def _instance_name(self) -> str:
        if self._name is not None:
            try:
                return str(self._name())
            except Exception:  # noqa: BLE001
                pass
        from app.core.network.discovery import instance_name  # noqa: PLC0415

        label = ""
        try:
            label = str(self._settings.get("comandas.discovery_name", "") or "")
        except Exception:  # noqa: BLE001
            pass
        return instance_name(label)

    def _all_ips(self) -> list[str]:
        try:
            if self._addresses is not None:
                return list(self._addresses())
            from app.core.network import netinfo  # noqa: PLC0415

            return [a.ip for a in netinfo.current()]
        except Exception:  # noqa: BLE001
            return []

    def status(self) -> dict:
        with self._lock:
            return dict(self._status)

    def _set(self, state: str, message: str) -> None:
        with self._lock:
            self._status = {"state": state, "message": message, "port": self.udp_port}

    # ---------------- ciclo de vida ----------------
    def start(self) -> bool:
        with self._lock:
            if self._running.is_set():
                return True
        if not self.enabled():
            self._set("disabled", "Búsqueda por broadcast desactivada.")
            return False
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            bind_exclusive(sock)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind((self._bind_host, self.udp_port))
            sock.settimeout(1.0)
        except OSError as exc:
            sock.close()
            self._set("error", f"No se pudo abrir UDP {self.udp_port} para la búsqueda "
                               f"por broadcast ({exc}). ¿Hay otra copia del programa "
                               "abierta? La detección mDNS y la conexión por IP siguen.")
            _log().warning("Broadcast: %s", self._status["message"])
            return False
        if self.udp_port == 0:
            self.udp_port = int(sock.getsockname()[1])
        self._sock = sock
        self._running.set()
        self._thread = threading.Thread(target=self._loop, name="BroadcastResponder",
                                        daemon=True)
        self._thread.start()
        self._set("listening", f"Responde a la búsqueda por broadcast en UDP "
                               f"{self.udp_port}.")
        _log().info("Broadcast: escuchando en UDP %s", self.udp_port)
        return True

    def stop(self) -> None:
        self._running.clear()
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3)
        self._set("off", "Búsqueda por broadcast detenida.")

    # ---------------- atención ----------------
    def _rate_ok(self, ip: str) -> bool:
        now = time.monotonic()
        hits = [t for t in self._hits.get(ip, []) if now - t < RATE_WINDOW]
        if len(hits) >= RATE_MAX:
            self._hits[ip] = hits
            return False
        hits.append(now)
        self._hits[ip] = hits
        if len(self._hits) > 512:                      # no crecer sin límite
            self._hits = {k: v for k, v in self._hits.items() if v and now - v[-1] < RATE_WINDOW}
        return True

    def build_reply(self, source_ip: str) -> dict:
        # SOLO IP reales (netinfo): nunca la de un adaptador virtual, aunque
        # la petición haya entrado por él (p. ej. desde WSL o una VM).
        ips = [ip for ip in self._all_ips() if ip]
        ip = local_ip_towards(source_ip) if source_ip else ""
        if ip not in ips:
            ip = ips[0] if ips else ""
        try:
            port = int(self._tcp_port())
        except Exception:  # noqa: BLE001
            port = 5510
        return {"app": "restaurant-pro", "protocol": 2, "name": self._instance_name(),
                "port": port, "ip": ip, "ips": ips}

    def handle(self, data: bytes, source: tuple) -> Optional[bytes]:
        """Respuesta (bytes) para un datagrama, o None si se ignora."""
        ip = str(source[0])
        if not is_request(data) or not allowed_source(ip) or not self._rate_ok(ip):
            return None
        reply = self.build_reply(ip)
        if not reply["ips"]:
            return None             # sin red local real: no hay nada que ofrecer
        return json.dumps(reply, ensure_ascii=False).encode("utf-8")

    def _loop(self) -> None:
        while self._running.is_set():
            sock = self._sock
            if sock is None:
                break
            try:
                data, source = sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                # Windows: ICMP «puerto inalcanzable» de un envío anterior
                # aparece como error en recvfrom; no es fatal.
                if not self._running.is_set():
                    break
                continue
            try:
                reply = self.handle(data, source)
                if reply is not None and self._running.is_set():
                    sock.sendto(reply, source)
                    self.replies += 1
            except Exception as exc:  # noqa: BLE001 — nunca tumbar el hilo
                _log().debug("Broadcast: respuesta fallida a %s: %s", source, exc)
