"""IP de ESTA PC para escribirla a mano en la APK.

Sin detección automática (ni mDNS ni broadcast): la PC solo muestra su IP y
el puerto; el usuario los escribe en el teléfono.

Cómo se obtiene la IP (de lo más fiable a lo menos):
  1. La IP que Windows usa DE VERDAD para salir a la red: se «conecta» un
     socket UDP hacia 8.8.8.8 / 1.1.1.1 (no envía nada) y se lee la
     dirección local que eligió el sistema. Si no hay internet, se prueba
     hacia direcciones típicas de módem (192.168.1.1, 192.168.0.1, 10.0.0.1,
     172.16.0.1). Funciona en cualquier PC sin importar el nombre de la
     tarjeta.
  2. La lista de adaptadores (GetAdaptersAddresses en Windows; ifaddr si
     está; si no, las IP del nombre del equipo) para saber si es Wi-Fi o
     Ethernet y para mostrar las demás IP.

Nunca se queda vacía si la PC tiene alguna IPv4 (aparte de 127.x): la mejor
va primero. Si la mejor es 169.254.x (el módem no dio dirección) o parece
de un adaptador virtual/VPN, se muestra igual con un aviso.
"""
from __future__ import annotations

import ipaddress
import socket
import sys
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable, Optional

# Adaptadores que casi nunca son la red del restaurante (van al final y con
# aviso; nunca se ocultan si son lo único que hay).
VIRTUAL_KEYWORDS = (
    "vethernet", "hyper-v", "wsl", "default switch", "virtualbox", "vmware",
    "docker", "tailscale", "zerotier", "hamachi", "tap-windows", "wintun",
    "wireguard", "openvpn", "fortinet", "anyconnect", "npcap loopback",
    "loopback", "bluetooth", "vboxnet", "virbr", "docker0",
)
# Hyper-V con la puerta de enlace de la PC = Ethernet real puenteada.
HYPERV_KEYWORDS = ("vethernet", "hyper-v")

IF_TYPE_ETHERNET = 6
IF_TYPE_LOOPBACK = 24
IF_TYPE_PROP_VIRTUAL = 53
IF_TYPE_TUNNEL = 131
IF_TYPE_WIFI = 71
_VIRTUAL_IF_TYPES = {IF_TYPE_LOOPBACK, IF_TYPE_PROP_VIRTUAL, IF_TYPE_TUNNEL}

_WIFI_WORDS = ("wi-fi", "wifi", "wireless", "wlan", "802.11", "wlp", "wlo")
_ETHERNET_WORDS = ("ethernet", "gbe", "gigabit", "family controller", "pcie fe",
                   "10/100", "eth", "enp", "eno", "ens", "usb lan")
KIND_LABELS = {"wifi": "Wi-Fi", "ethernet": "Ethernet", "other": "Red"}

_PRIVATE = (ipaddress.IPv4Network("10.0.0.0/8"),
            ipaddress.IPv4Network("172.16.0.0/12"),
            ipaddress.IPv4Network("192.168.0.0/16"))

ROUTE_TARGETS = (("8.8.8.8", 80), ("1.1.1.1", 80), ("192.168.1.1", 80),
                 ("192.168.0.1", 80), ("10.0.0.1", 80), ("172.16.0.1", 80))

WARN_APIPA = ("El módem no le dio dirección a esta PC (169.254…). Desconecta y "
              "vuelve a conectar el cable o reinicia el módem.")
WARN_VIRTUAL = ("Esta dirección parece de un adaptador virtual o VPN. Si el teléfono "
                "no conecta, prueba con las otras direcciones o revisa el cable/WiFi.")
WARN_PUBLIC = ("Esta dirección no es de red local: el cable puede ir a un módem en "
               "modo puente distinto del que da el WiFi al teléfono.")


@dataclass
class RawIp:
    """Una IPv4 tal como la reporta el sistema."""
    ip: str
    prefix: int = 24
    alias: str = ""
    description: str = ""
    if_type: Optional[int] = None
    up: bool = True
    has_gateway: Optional[bool] = None      # None = desconocido
    metric: Optional[int] = None


@dataclass
class AdapterIp:
    """IP de la PC tal como se muestra en el panel."""
    ip: str
    prefix: int
    adapter_alias: str
    description: str
    has_default_gateway: bool
    route_metric: int
    kind: str                               # wifi | ethernet | other
    primary: bool = False                   # la que se muestra en grande
    in_route: bool = False                  # Windows sale a la red por aquí
    warning: str = ""                       # aviso si quizá no sirve

    @property
    def kind_label(self) -> str:
        return KIND_LABELS.get(self.kind, "Red")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["kindLabel"] = self.kind_label
        alias = self.adapter_alias.strip()
        generic = alias.lower() in ("", "wi-fi", "wifi", "ethernet", self.kind_label.lower())
        data["adapter"] = (self.description or alias) if generic else alias
        return data


# ----------------------------------------------------------------------
# Reglas
# ----------------------------------------------------------------------

def _addr(ip: str) -> Optional[ipaddress.IPv4Address]:
    try:
        return ipaddress.IPv4Address(str(ip or "").strip())
    except ValueError:
        return None


def usable(ip: str) -> bool:
    """Cualquier IPv4 que pueda ser de la PC (no 127.x, 0.0.0.0, multicast…)."""
    a = _addr(ip)
    return bool(a) and not (a.is_loopback or a.is_unspecified or a.is_multicast
                            or str(a) == "255.255.255.255")


def is_private(ip: str) -> bool:
    a = _addr(ip)
    return bool(a) and any(a in n for n in _PRIVATE)


def is_apipa(ip: str) -> bool:
    a = _addr(ip)
    return bool(a) and a.is_link_local


def _words(text: str) -> str:
    return f" {str(text or '').lower()} "


def looks_virtual(alias: str, description: str, if_type: Optional[int] = None,
                  has_gateway: Optional[bool] = None) -> bool:
    if if_type in _VIRTUAL_IF_TYPES:
        return True
    text = _words(f"{alias} {description}")
    low = str(alias or "").lower()
    # nombres de Linux/macOS (veth0, br-xxxx, tun0…); «vEthernet» es Hyper-V
    # y se decide abajo según tenga o no la puerta de enlace
    linux_virtual = low.startswith(("veth", "br-", "tun", "utun")) and \
        not low.startswith("vethernet")
    if linux_virtual or low == "lo":
        return True
    hit = [w for w in VIRTUAL_KEYWORDS if w in text]
    if not hit:
        return False
    # Hyper-V con la puerta de enlace = la red física puenteada
    if has_gateway and all(w in HYPERV_KEYWORDS for w in hit):
        return False
    return True


def adapter_kind(alias: str = "", description: str = "",
                 if_type: Optional[int] = None) -> str:
    if if_type == IF_TYPE_WIFI:
        return "wifi"
    text = _words(f"{alias} {description}")
    if any(w in text for w in _WIFI_WORDS):
        return "wifi"
    if if_type == IF_TYPE_ETHERNET or any(w in text for w in _ETHERNET_WORDS):
        return "ethernet"
    return "other"


def choose(raw: list[RawIp], route_ip: str = "") -> list[AdapterIp]:
    """Ordena las IP de la PC: la que más probablemente ve el teléfono primero.

    Nunca devuelve vacío si hay alguna IPv4 utilizable (incluida la de la
    ruta aunque no salga en la lista de adaptadores).
    """
    items: dict[str, RawIp] = {}
    for r in raw:
        ip = str(r.ip or "").strip()
        if not usable(ip) or not r.up:
            continue
        old = items.get(ip)
        # si una IP sale en varias fuentes, quedarse con la más completa
        if old is None or (not old.description and r.description) or \
                (old.has_gateway is None and r.has_gateway is not None):
            items[ip] = r
    route_ip = route_ip if usable(route_ip) else ""
    if route_ip and route_ip not in items:
        items[route_ip] = RawIp(route_ip, 24, "", "", None, True, True, None)

    out: list[AdapterIp] = []
    for ip, r in items.items():
        in_route = ip == route_ip
        has_gw = bool(r.has_gateway) if r.has_gateway is not None else in_route
        virtual = looks_virtual(r.alias, r.description, r.if_type, has_gw or in_route)
        warning = (WARN_APIPA if is_apipa(ip) else
                   WARN_VIRTUAL if virtual else
                   WARN_PUBLIC if not is_private(ip) else "")
        kind = adapter_kind(r.alias, r.description, r.if_type)
        out.append(AdapterIp(
            ip=ip, prefix=int(r.prefix or 24), adapter_alias=str(r.alias or ""),
            description=str(r.description or ""), has_default_gateway=has_gw,
            route_metric=int(r.metric if r.metric is not None else 9999),
            kind=kind, in_route=in_route, warning=warning))

    def key(a: AdapterIp) -> tuple:
        return (is_apipa(a.ip),                    # 169.254 al final
                a.warning == WARN_VIRTUAL,         # virtuales/VPN después
                not a.in_route,                    # la que usa Windows para salir
                not a.has_default_gateway,
                not is_private(a.ip),
                a.kind == "other",
                a.route_metric)

    out.sort(key=key)
    if out:
        out[0].primary = True
    return out


def other_addresses(addresses: list[AdapterIp]) -> list[AdapterIp]:
    """Las demás IP útiles para mostrar (sin 169.254 ni virtuales)."""
    return [a for a in addresses[1:] if not a.warning]


# ----------------------------------------------------------------------
# Fuentes de datos
# ----------------------------------------------------------------------

def route_ipv4() -> str:
    """IP local que Windows usa para salir (UDP connect: no envía paquetes)."""
    for target in ROUTE_TARGETS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(target)
            ip = str(sock.getsockname()[0])
            if usable(ip):
                return ip
        except OSError:
            pass
        finally:
            sock.close()
    return ""


def _hostname_raw() -> list[RawIp]:
    out = []
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            out.append(RawIp(ip=ip))
    except OSError:
        pass
    return out


def _ifaddr_raw() -> list[RawIp]:
    import ifaddr  # noqa: PLC0415 — opcional

    out: list[RawIp] = []
    for adapter in ifaddr.get_adapters():
        for ip in adapter.ips:
            if isinstance(ip.ip, str):
                nice = str(adapter.nice_name or "")
                name = str(adapter.name or "")
                alias = nice if sys.platform.startswith("win") else (nice or name)
                out.append(RawIp(ip=ip.ip, prefix=int(ip.network_prefix or 24), alias=alias))
    return out


def _linux_raw() -> list[RawIp]:
    gws: dict[str, int] = {}
    try:
        with open("/proc/net/route", encoding="ascii") as fh:
            next(fh, None)
            for line in fh:
                parts = line.split()
                if len(parts) >= 7 and parts[1] == "00000000":
                    try:
                        gws[parts[0]] = int(parts[6])
                    except ValueError:
                        gws[parts[0]] = 0
    except OSError:
        pass
    raw = _ifaddr_raw()
    for item in raw:
        item.has_gateway = item.alias in gws
        item.metric = gws.get(item.alias, 1000)
    return raw


def _windows_raw() -> list[RawIp]:   # pragma: no cover - solo Windows
    """GetAdaptersAddresses con puertas de enlace y métrica IPv4."""
    import ctypes
    from ctypes import wintypes

    class SOCKADDR(ctypes.Structure):
        _fields_ = [("sa_family", ctypes.c_ushort), ("sa_data", ctypes.c_ubyte * 14)]

    class SOCKET_ADDRESS(ctypes.Structure):
        _fields_ = [("lpSockaddr", ctypes.POINTER(SOCKADDR)), ("iSockaddrLength", ctypes.c_int)]

    class UNICAST(ctypes.Structure):
        pass

    UNICAST._fields_ = [
        ("Length", wintypes.ULONG), ("Flags", wintypes.DWORD),
        ("Next", ctypes.POINTER(UNICAST)), ("Address", SOCKET_ADDRESS),
        ("PrefixOrigin", ctypes.c_int), ("SuffixOrigin", ctypes.c_int),
        ("DadState", ctypes.c_int), ("ValidLifetime", wintypes.ULONG),
        ("PreferredLifetime", wintypes.ULONG), ("LeaseLifetime", wintypes.ULONG),
        ("OnLinkPrefixLength", ctypes.c_ubyte)]

    class GATEWAY(ctypes.Structure):
        pass

    GATEWAY._fields_ = [
        ("Length", wintypes.ULONG), ("Reserved", wintypes.DWORD),
        ("Next", ctypes.POINTER(GATEWAY)), ("Address", SOCKET_ADDRESS)]

    class ADAPTER(ctypes.Structure):
        pass

    ADAPTER._fields_ = [
        ("Length", wintypes.ULONG), ("IfIndex", wintypes.DWORD),
        ("Next", ctypes.POINTER(ADAPTER)), ("AdapterName", ctypes.c_char_p),
        ("FirstUnicastAddress", ctypes.POINTER(UNICAST)),
        ("FirstAnycastAddress", ctypes.c_void_p),
        ("FirstMulticastAddress", ctypes.c_void_p),
        ("FirstDnsServerAddress", ctypes.c_void_p),
        ("DnsSuffix", ctypes.c_wchar_p), ("Description", ctypes.c_wchar_p),
        ("FriendlyName", ctypes.c_wchar_p),
        ("PhysicalAddress", ctypes.c_ubyte * 8),
        ("PhysicalAddressLength", wintypes.ULONG), ("Flags", wintypes.ULONG),
        ("Mtu", wintypes.ULONG), ("IfType", wintypes.ULONG),
        ("OperStatus", ctypes.c_int), ("Ipv6IfIndex", wintypes.ULONG),
        ("ZoneIndices", wintypes.ULONG * 16), ("FirstPrefix", ctypes.c_void_p),
        ("TransmitLinkSpeed", ctypes.c_ulonglong), ("ReceiveLinkSpeed", ctypes.c_ulonglong),
        ("FirstWinsServerAddress", ctypes.c_void_p),
        ("FirstGatewayAddress", ctypes.POINTER(GATEWAY)),
        ("Ipv4Metric", wintypes.ULONG), ("Ipv6Metric", wintypes.ULONG)]

    AF_INET = 2
    GAA_FLAG_SKIP_ANYCAST = 0x2
    GAA_FLAG_SKIP_MULTICAST = 0x4
    GAA_FLAG_SKIP_DNS_SERVER = 0x8
    GAA_FLAG_INCLUDE_GATEWAYS = 0x80
    flags = (GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER
             | GAA_FLAG_INCLUDE_GATEWAYS)
    iphlpapi = ctypes.windll.iphlpapi
    size = wintypes.ULONG(16 * 1024)
    for _ in range(4):
        buf = ctypes.create_string_buffer(size.value)
        ret = iphlpapi.GetAdaptersAddresses(AF_INET, flags, None, buf, ctypes.byref(size))
        if ret == 111:              # ERROR_BUFFER_OVERFLOW: reintentar con el tamaño pedido
            continue
        if ret != 0:
            raise OSError(f"GetAdaptersAddresses devolvió {ret}")
        break
    else:
        raise OSError("GetAdaptersAddresses: búfer insuficiente")

    def ipv4(sa: SOCKET_ADDRESS) -> str:
        if not sa.lpSockaddr or sa.lpSockaddr.contents.sa_family != AF_INET:
            return ""
        data = bytes(sa.lpSockaddr.contents.sa_data)
        return socket.inet_ntoa(data[2:6])

    out: list[RawIp] = []
    node = ctypes.cast(buf, ctypes.POINTER(ADAPTER))
    while node:
        ad = node.contents
        has_gw = False
        gw = ad.FirstGatewayAddress
        while gw:
            g = ipv4(gw.contents.Address)
            if g and g != "0.0.0.0":
                has_gw = True
                break
            gw = gw.contents.Next
        uni = ad.FirstUnicastAddress
        while uni:
            ip = ipv4(uni.contents.Address)
            if ip:
                out.append(RawIp(ip=ip, prefix=int(uni.contents.OnLinkPrefixLength or 24),
                                 alias=str(ad.FriendlyName or ""),
                                 description=str(ad.Description or ""),
                                 if_type=int(ad.IfType), up=int(ad.OperStatus) == 1,
                                 has_gateway=has_gw, metric=int(ad.Ipv4Metric)))
            uni = uni.contents.Next
        node = ad.Next
    return out


def collect_raw() -> tuple[list[RawIp], str]:
    """(IPs del sistema, fuentes usadas). Nunca lanza."""
    sources: list[tuple[str, Callable[[], list[RawIp]]]] = []
    if sys.platform.startswith("win"):
        sources.append(("GetAdaptersAddresses", _windows_raw))
        sources.append(("ifaddr", _ifaddr_raw))        # respaldo si ctypes falla
    elif sys.platform.startswith("linux"):
        sources.append(("ifaddr", _linux_raw))
    else:
        sources.append(("ifaddr", _ifaddr_raw))
    raw: list[RawIp] = []
    used = []
    for name, fn in sources:
        try:
            raw = fn()
            used.append(name)
            break
        except Exception as exc:  # noqa: BLE001
            _log().warning("Red: fuente %s falló: %s", name, exc)
    # siempre se suman las IP del nombre del equipo (respaldo sin dependencias)
    extra = [r for r in _hostname_raw() if r.ip not in {x.ip for x in raw}]
    if extra:
        raw = raw + extra
        used.append("nombre del equipo")
    return raw, "+".join(used) or "ninguna"


# ----------------------------------------------------------------------
# API pública
# ----------------------------------------------------------------------

def _log() -> Any:
    try:
        from app.application import log  # noqa: PLC0415

        return log
    except Exception:  # noqa: BLE001
        import logging

        return logging.getLogger("restpro.netinfo")


_last_logged: Optional[tuple] = None
_log_lock = threading.Lock()


def _log_if_changed(addresses: list[AdapterIp], raw: list[RawIp], route_ip: str,
                    source: str) -> None:
    global _last_logged
    key = tuple((a.ip, a.warning) for a in addresses) + (route_ip,)
    with _log_lock:
        if key == _last_logged:
            return
        _last_logged = key
    log = _log()
    if addresses:
        p = addresses[0]
        log.info("Red: IP de esta PC %s (%s, %s)%s [ruta %s, fuente %s]", p.ip,
                 p.kind_label, p.adapter_alias or p.description or "?",
                 f" — aviso: {p.warning}" if p.warning else "", route_ip or "-", source)
        for a in addresses[1:]:
            log.info("Red: otra IP %s (%s, %s)%s", a.ip, a.kind_label,
                     a.adapter_alias or a.description or "?",
                     " — no se muestra" if a.warning else "")
    else:
        log.warning("Red: esta PC no tiene ninguna IPv4 [fuente %s]", source)
        for r in raw:
            log.warning("Red:   leído %r | %r | %s activo=%s", r.alias, r.description,
                        r.ip, r.up)


_state: dict[str, Any] = {"addresses": None, "ts": 0.0}
_state_lock = threading.Lock()
CACHE_SECONDS = 4.0


def pc_addresses(raw: Optional[list[RawIp]] = None, route_ip: Optional[str] = None,
                 log: bool = True) -> list[AdapterIp]:
    """IP de esta PC, la principal primero. Sin argumentos lee el sistema."""
    system = raw is None
    source = "datos dados"
    if raw is None:
        raw, source = collect_raw()
    if route_ip is None:
        route_ip = route_ipv4()
    addresses = choose(raw, route_ip)
    if system:
        with _state_lock:
            _state.update(addresses=list(addresses), ts=time.monotonic())
    if log:
        _log_if_changed(addresses, raw, route_ip, source)
    return addresses


def current(max_age: float = CACHE_SECONDS) -> list[AdapterIp]:
    """Como pc_addresses() pero reutiliza una lectura de hace < max_age s."""
    with _state_lock:
        cached, ts = _state["addresses"], float(_state["ts"])
    if cached is not None and time.monotonic() - ts < max_age:
        return list(cached)
    return pc_addresses()


def primary_ip() -> str:
    addresses = current()
    return addresses[0].ip if addresses else ""
