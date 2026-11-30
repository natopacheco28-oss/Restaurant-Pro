"""Detección automática del servidor de comandas en la red local (mDNS/DNS-SD).

La PC anuncia el servicio ``_restaurantpro._tcp.local.`` para que Restaurant
Pro Móvil (APK) la encuentre sin escribir la IP. La conexión manual por IP y
puerto sigue funcionando igual: esto es solo un "letrero" en la red.

Qué se publica (y nada más):
    * nombre de instancia: «Restaurant Pro - <nombre de la caja>»
      (si otra PC ya lo usa se anuncia «… - Caja (2)», «(3)»…)
    * puerto TCP REAL del servidor de comandas (``comandas.port``)
    * direcciones IPv4 locales utilizables (sin loopback, 0.0.0.0, APIPA
      169.254.x ni adaptadores virtuales si hay uno real)
    * TXT exacto: ``app=restaurant-pro`` y ``protocol=2``

NO se publican PIN, tokens, usuarios, nombre del negocio ni comandas.

SEGURIDAD: mDNS no autentica a nadie. Cualquier equipo de la red puede
anunciar el mismo tipo de servicio; el TXT solo sirve para saber si el
protocolo es compatible. El inicio de sesión (usuario + PIN) y el PIN de
red opcional siguen siendo los mismos de siempre.

Diseño: un único hilo de trabajo reconcilia el estado deseado (puerto o
"retirado") con lo publicado. Así no hay anuncios duplicados, el registro
(que tarda ~1–2 s por el sondeo de nombres) no congela la interfaz y los
cambios de red se detectan revisando las direcciones cada pocos segundos.
Si mDNS falla, se registra un mensaje claro y el servidor TCP sigue igual.
"""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import threading
import time
from typing import Any, Callable, Optional

SERVICE_TYPE = "_restaurantpro._tcp.local."
INSTANCE_PREFIX = "Restaurant Pro"
DEFAULT_LABEL = "Caja"
# Valores TXT EXACTOS (compatibilidad, no autenticación).
TXT_PROPERTIES = {"app": "restaurant-pro", "protocol": "2"}

# Cada cuánto se revisan las direcciones de red (cambio de WiFi, cable…).
NETWORK_CHECK_SECONDS = 15.0
# Espera máxima al retirar el anuncio (paquetes de despedida) al cerrar.
WITHDRAW_TIMEOUT = 4.0
# Consulta previa para saber si otra PC ya usa el nombre (ms por nombre).
NAME_PROBE_MS = 1500
MAX_NAME_TRIES = 9

# Rangos que casi siempre son adaptadores VIRTUALES (VirtualBox host-only,
# Docker/WSL/Hyper-V): los teléfonos no los alcanzan.
_VIRTUAL_PREFIXES = ("192.168.56.", "192.168.99.") + tuple(
    f"172.{n}." for n in range(17, 32))
# Nombres de adaptador típicos de redes virtuales/VPN (ifaddr los expone).
_VIRTUAL_NAMES = ("vethernet", "virtualbox", "vmware", "hyper-v", "docker",
                  "wsl", "vbox", "veth", "br-", "virbr", "tailscale",
                  "zerotier", "loopback")


# ----------------------------------------------------------------------
# Direcciones
# ----------------------------------------------------------------------

def is_usable_ipv4(ip: str) -> bool:
    """IPv4 privada que un teléfono de la misma red puede alcanzar."""
    try:
        addr = ipaddress.IPv4Address(str(ip).strip())
    except ValueError:
        return False
    return (addr.is_private and not addr.is_loopback and not addr.is_link_local
            and not addr.is_unspecified and not addr.is_multicast
            and not addr.is_reserved)


def _primary_ipv4() -> str:
    """IP del adaptador con la ruta principal (no envía paquetes)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        return str(sock.getsockname()[0])
    except OSError:
        return ""
    finally:
        sock.close()


def _adapter_ipv4() -> list[tuple[str, str]]:
    """(ip, nombre de adaptador) de las interfaces con IPv4 asignada.

    ``ifaddr`` (dependencia de zeroconf) solo devuelve adaptadores con
    dirección: un adaptador desconectado no aparece o queda en 169.254.x,
    que se descarta después.
    """
    out: list[tuple[str, str]] = []
    try:
        import ifaddr  # noqa: PLC0415

        for adapter in ifaddr.get_adapters():
            # «Descripción | nombre interno»: la descripción se muestra en
            # Configuración; ambas sirven para reconocer WiFi/Ethernet/virtual.
            label = f"{adapter.nice_name or ''} | {adapter.name or ''}"
            for ip in adapter.ips:
                if isinstance(ip.ip, str):
                    out.append((ip.ip, label))
    except Exception:
        pass
    return out


_WIFI_WORDS = ("wi-fi", "wifi", "wireless", "wlan", "802.11", "wlp", "wlo")
_ETHERNET_WORDS = ("ethernet", "gbe", "gigabit", "family controller", "pcie fe",
                   "10/100", "lan ", "eth", "enp", "eno", "ens", "usb lan")


def adapter_kind(label: str = "", ip: str = "") -> str:
    """«wifi», «ethernet», «virtual» u «otro» según el nombre del adaptador."""
    low = f" {label or ''} ".lower()
    if any(word in low for word in _VIRTUAL_NAMES) or (
            ip and str(ip).startswith(_VIRTUAL_PREFIXES) and not label):
        return "virtual"
    if any(word in low for word in _WIFI_WORDS):
        return "wifi"
    if any(word in low for word in _ETHERNET_WORDS):
        return "ethernet"
    if ip and str(ip).startswith(_VIRTUAL_PREFIXES):
        return "virtual"
    return "otro"


KIND_LABELS = {"wifi": "WiFi", "ethernet": "Ethernet", "virtual": "Virtual",
               "otro": "Red"}


def local_ipv4_details(primary: Optional[str] = None,
                       adapters: Optional[list[tuple[str, str]]] = None) -> list[dict]:
    """TODAS las IPv4 utilizables de esta PC con su tipo de adaptador.

    Orden: la de la ruta principal, luego las reales (Ethernet/WiFi/otras) y
    al final las virtuales. La de la ruta principal NUNCA se toma como
    virtual: es la que llega al router (p. ej. Ethernet detrás de un
    conmutador de Hyper-V o una red de oficina 172.16–31.x).
    """
    primary = _primary_ipv4() if primary is None else primary
    adapters = _adapter_ipv4() if adapters is None else adapters
    labels: dict[str, str] = {}
    for ip, label in adapters:
        labels.setdefault(str(ip), str(label or ""))
    out: list[dict] = []
    seen: set[str] = set()

    def add(ip: str, label: str, is_primary: bool) -> None:
        ip = str(ip or "").strip()
        if not is_usable_ipv4(ip) or ip in seen:
            return
        seen.add(ip)
        kind = adapter_kind(label, ip)
        if is_primary and kind == "virtual":
            # p. ej. «vEthernet (Externo)»: Ethernet real puenteada por Hyper-V
            kind = "ethernet" if "ethernet" in str(label).lower() else "otro"
        shown = str(label or "").split(" | ")[0]
        out.append({"ip": ip, "kind": kind, "kindLabel": KIND_LABELS[kind],
                    "adapter": " ".join(shown.split())[:60],
                    "primary": bool(is_primary), "virtual": kind == "virtual"})

    if primary:
        add(primary, labels.get(primary, ""), True)
    for ip, label in adapters:
        add(ip, label, False)
    out.sort(key=lambda d: (not d["primary"], d["virtual"]))
    return out


def local_ipv4_addresses(primary: Optional[str] = None,
                         adapters: Optional[list[tuple[str, str]]] = None) -> list[str]:
    """IPv4 a anunciar, la de la ruta principal primero.

    Descarta loopback, 0.0.0.0, APIPA y públicas. Los adaptadores virtuales
    solo se usan si no hay ningún adaptador real con red. Con Ethernet y
    WiFi a la vez se anuncian AMBAS.
    """
    details = local_ipv4_details(primary, adapters)
    real = [d["ip"] for d in details if not d["virtual"]]
    return real or [d["ip"] for d in details]


# ----------------------------------------------------------------------
# Nombres
# ----------------------------------------------------------------------

def instance_name(label: str = "") -> str:
    """«Restaurant Pro - Caja»: máx. 63 bytes UTF-8, sin puntos ni control."""
    clean = re.sub(r"[\x00-\x1f\x7f]", "", str(label or "")).replace(".", " ")
    clean = re.sub(r"\s+", " ", clean).strip() or DEFAULT_LABEL
    name = f"{INSTANCE_PREFIX} - {clean}"
    while len(name.encode("utf-8")) > 63:
        name = name[:-1].rstrip()
    return name


def numbered_name(base: str, n: int) -> str:
    """«Restaurant Pro - Caja (2)» respetando el límite de 63 bytes."""
    if n <= 1:
        return base
    suffix = f" ({n})"
    while len((base + suffix).encode("utf-8")) > 63:
        base = base[:-1].rstrip()
    return base + suffix


def host_label(hostname: Optional[str] = None) -> str:
    """Nombre de host DNS válido para el registro SRV (restaurantpro-<pc>)."""
    raw = (hostname if hostname is not None else socket.gethostname()) or "pc"
    raw = raw.split(".")[0].lower()
    raw = re.sub(r"[^a-z0-9-]+", "-", raw).strip("-") or "pc"
    return f"restaurantpro-{raw}"[:63].rstrip("-")


# ----------------------------------------------------------------------
# Anunciante
# ----------------------------------------------------------------------

def _default_factory(addresses: list[str]) -> Any:
    """Crea la instancia real de zeroconf limitada a esas interfaces IPv4."""
    from zeroconf import IPVersion, Zeroconf  # noqa: PLC0415

    return Zeroconf(interfaces=list(addresses), ip_version=IPVersion.V4Only)


def _default_service_info(port: int, name: str, server: str,
                          addresses: list[str]) -> Any:
    from zeroconf import ServiceInfo  # noqa: PLC0415

    return ServiceInfo(SERVICE_TYPE, f"{name}.{SERVICE_TYPE}", port=int(port),
                       properties=dict(TXT_PROPERTIES), server=server,
                       parsed_addresses=list(addresses))


def _log() -> Any:
    try:
        from app.application import log  # noqa: PLC0415

        return log
    except Exception:  # pragma: no cover — fuera de la app
        import logging

        return logging.getLogger("restaurante_pro")


class ServiceAdvertiser:
    """Publica/retira el anuncio mDNS del servidor de comandas.

    API (segura de llamar desde cualquier hilo, nunca lanza excepciones):
        publish(port)   → anunciar (o actualizar el puerto)
        withdraw()      → retirar el anuncio (espera los paquetes de despedida)
        refresh()       → revisar la red ahora
        shutdown()      → retirar y terminar el hilo
        status()        → dict con state/message/name/port/addresses
    """

    def __init__(self, settings: Any = None,
                 zeroconf_factory: Optional[Callable[[list[str]], Any]] = None,
                 service_info_factory: Optional[Callable[..., Any]] = None,
                 address_provider: Optional[Callable[[], list[str]]] = None,
                 hostname: Optional[str] = None,
                 check_interval: float = NETWORK_CHECK_SECONDS) -> None:
        self._settings = settings
        self._custom_factory = zeroconf_factory is not None
        self._factory = zeroconf_factory or _default_factory
        self._info_factory = service_info_factory or _default_service_info
        self._addresses = address_provider or local_ipv4_addresses
        self._hostname = hostname
        self._interval = float(check_interval)

        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._idle = threading.Event()
        self._idle.set()
        self._stopping = False
        self._thread: Optional[threading.Thread] = None
        self._desired_port: Optional[int] = None

        # Estado publicado (solo lo toca el hilo de trabajo / _reconcile)
        self._zc: Any = None
        self._info: Any = None
        self._published_key: Optional[tuple] = None
        self._status = {"state": "off", "message": "Detección automática detenida.",
                        "name": "", "port": 0, "addresses": [], "duplicate": False}
        self._last_logged = ""

    # ---------------- configuración ----------------
    def enabled(self) -> bool:
        if not self._custom_factory and os.environ.get("RESTPRO_NO_MDNS") == "1":
            return False
        try:
            return bool(self._settings.get("comandas.discovery", True)) \
                if self._settings is not None else True
        except Exception:
            return True

    def label(self) -> str:
        try:
            value = self._settings.get("comandas.discovery_name", "") \
                if self._settings is not None else ""
        except Exception:
            value = ""
        return str(value or DEFAULT_LABEL)

    # ---------------- API pública ----------------
    def publish(self, port: int) -> None:
        with self._lock:
            self._desired_port = int(port)
            self._idle.clear()
            self._ensure_thread()
            # dentro del candado: el hilo no puede marcarse "inactivo" entre
            # idle.clear() y wake.set()
            self._wake.set()

    def withdraw(self, wait: bool = True, timeout: float = WITHDRAW_TIMEOUT) -> None:
        with self._lock:
            self._desired_port = None
            running = self._thread is not None and self._thread.is_alive()
            if running:
                self._idle.clear()
                self._wake.set()
        if running:
            if wait:
                self._idle.wait(timeout)
        else:
            self._reconcile()           # sin hilo: retirar aquí mismo

    def refresh(self) -> None:
        self._wake.set()

    def shutdown(self, timeout: float = WITHDRAW_TIMEOUT) -> None:
        self.withdraw(wait=True, timeout=timeout)
        with self._lock:
            self._stopping = True
            thread, self._thread = self._thread, None
        self._wake.set()
        if thread is not None:
            thread.join(timeout)
        self._reconcile()               # por si el hilo no alcanzó a cerrar

    def status(self) -> dict:
        with self._lock:
            return dict(self._status, addresses=list(self._status["addresses"]))

    def wait_idle(self, timeout: float = 5.0) -> bool:
        """Para pruebas/diagnóstico: espera a que termine la reconciliación."""
        return self._idle.wait(timeout)

    # ---------------- hilo de trabajo ----------------
    def _ensure_thread(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stopping = False
        self._thread = threading.Thread(target=self._run, name="MdnsAdvertiser",
                                        daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while True:
            self._wake.wait(self._interval)
            self._wake.clear()
            with self._lock:
                stopping = self._stopping
            if stopping:
                break
            self._reconcile()
            with self._lock:
                if self._wake.is_set():
                    continue            # hubo otra orden mientras trabajaba
                if self._desired_port is None:
                    # nada que anunciar: el hilo termina (sin hilos ociosos);
                    # el próximo publish() crea uno nuevo
                    if self._thread is threading.current_thread():
                        self._thread = None
                    self._idle.set()
                    return
                self._idle.set()
        self._idle.set()

    # ---------------- reconciliación ----------------
    def _set_status(self, state: str, message: str, level: str = "info",
                    **extra: Any) -> None:
        with self._lock:
            self._status = {"state": state, "message": message,
                            "name": extra.get("name", ""),
                            "port": int(extra.get("port", 0) or 0),
                            "addresses": list(extra.get("addresses", [])),
                            "duplicate": bool(extra.get("duplicate", False))}
        if message != self._last_logged:
            self._last_logged = message
            getattr(_log(), level, _log().info)("mDNS: %s", message)

    def _close(self) -> None:
        """Retira el servicio (despedida) y libera los sockets de zeroconf."""
        zc, info = self._zc, self._info
        self._zc = self._info = None
        self._published_key = None
        if zc is None:
            return
        if info is not None:
            try:
                zc.unregister_service(info)
            except Exception as exc:  # noqa: BLE001
                _log().warning("mDNS: no se pudo retirar el anuncio: %s", exc)
        try:
            zc.close()
        except Exception as exc:  # noqa: BLE001
            _log().warning("mDNS: error al cerrar zeroconf: %s", exc)

    def _free_name(self, zc: Any, name: str, server: str) -> str:
        """Primer nombre libre: pregunta en la red si otra PC ya lo anuncia.

        zeroconf solo detecta duplicados que ya tiene en su caché, y una
        instancia recién creada no tiene nada; por eso se consulta antes.
        Un registro con NUESTRO host (anuncio viejo de esta misma PC) no
        cuenta como duplicado.
        """
        lookup = getattr(zc, "get_service_info", None)
        if lookup is None:
            return name
        for n in range(1, MAX_NAME_TRIES + 1):
            candidate = numbered_name(name, n)
            try:
                found = lookup(SERVICE_TYPE, f"{candidate}.{SERVICE_TYPE}", NAME_PROBE_MS)
            except Exception:  # noqa: BLE001
                found = None
            if found is None:
                return candidate
            if str(getattr(found, "server", "") or "").lower() == server.lower():
                return candidate        # es esta misma PC
        return name

    def _reconcile(self) -> None:
        with self._lock:
            port = self._desired_port
        try:
            if port is None or not self.enabled():
                had = self._zc is not None
                self._close()
                if port is None:
                    self._set_status("off", "Anuncio retirado." if had
                                     else "Detección automática detenida.")
                else:
                    self._set_status("disabled", "Detección automática desactivada "
                                     "en Configuración (la conexión manual sigue activa).")
                return

            try:
                addresses = [ip for ip in self._addresses() if is_usable_ipv4(ip)]
            except Exception:  # noqa: BLE001
                addresses = []
            if not addresses:
                self._close()
                self._set_status("no_network", "Sin red local IPv4 utilizable; se "
                                 "reintentará al detectar una conexión.", "warning",
                                 port=port)
                return

            name = instance_name(self.label())
            key = (int(port), tuple(addresses), name)
            if key == self._published_key:
                return                  # ya publicado tal cual: no duplicar

            self._close()               # cambió puerto/red/nombre: re-anunciar
            zc = self._factory(addresses)
            self._zc = zc
            server = f"{host_label(self._hostname)}.local."
            free = self._free_name(zc, name, server)
            info = self._info_factory(port, free, server, addresses)
            # allow_name_change: segunda protección si el conflicto aparece
            # justo durante el registro (zeroconf añade «-2»).
            zc.register_service(info, allow_name_change=True)
            self._info = info
            self._published_key = key
            published = str(getattr(info, "name", name) or name)
            if published.endswith("." + SERVICE_TYPE):
                published = published[: -len(SERVICE_TYPE) - 1]
            note = ""
            if published != name:
                note = (f" Otra PC ya usaba «{name}»; cambia el nombre en "
                        "Configuración para distinguirlas.")
            self._set_status(
                "published",
                f"Anunciado como «{published}» en {', '.join(addresses)} "
                f"puerto {port}.{note}", name=published, port=port,
                addresses=addresses, duplicate=bool(note))
        except ImportError:
            self._close()
            self._set_status("unavailable", "Detección automática no disponible "
                             "(falta la biblioteca zeroconf). Usa la conexión "
                             "manual por IP.", "warning", port=port or 0)
        except Exception as exc:  # noqa: BLE001
            self._close()
            self._set_status("error", f"No se pudo anunciar en la red ({exc}). "
                             "Revisa el firewall (UDP 5353); la conexión manual por "
                             "IP sigue funcionando.", "warning", port=port or 0)


def wait_until(predicate: Callable[[], bool], timeout: float = 5.0) -> bool:
    """Utilidad de pruebas: espera activa breve."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()
