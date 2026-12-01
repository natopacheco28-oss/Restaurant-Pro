"""IP REAL de esta PC en la red del restaurante (una sola función compartida).

La IP no la «genera» el programa: la asigna el router (DHCP). Aquí se
DETECTA bien, para el panel, el anuncio mDNS, la respuesta por broadcast y
el log.

Reglas:
  * Solo IPv4 privadas RFC 1918 (10/8, 172.16/12, 192.168/16). Se
    descartan 127.x, 169.254.x, 0.0.0.0, 255.255.255.255, multicast,
    100.64/10 (Tailscale/CGNAT), públicas e IPv6.
  * Se descartan adaptadores caídos y VIRTUALES (WSL, Hyper-V, Docker,
    VirtualBox, VMware, VPN, loopback, Bluetooth…), POR ADAPTADOR y nunca por
    número: una red WiFi real 172.20.x es válida.
    Única excepción, documentada: un adaptador de la familia Hyper-V que
    tiene la PUERTA DE ENLACE predeterminada del equipo es la red física
    real puenteada por un conmutador «Externo» (o la tarjeta de red de una
    máquina virtual). Los vEthernet internos (WSL, «Default Switch»)
    nunca tienen la puerta de enlace del equipo, así que siempre se
    descartan.
  * Orden: 1) la IP a la que ya se conectó una APK (si sigue en un
    adaptador real); 2) adaptadores con puerta de enlace, primero el de la
    ruta principal y luego por métrica; 3) WiFi/Ethernet sin puerta de
    enlace. Si no queda ninguna → «Sin red local» (lista vacía).

Fuentes de datos (en este orden, siempre con respaldo):
  * Windows: GetAdaptersAddresses (iphlpapi, ctypes): alias, descripción,
    tipo (IfType), estado, prefijo, puertas de enlace y métrica IPv4.
    Sin PowerShell: es rápido y no abre ventanas.
  * Linux: ifaddr + /proc/net/route (puerta de enlace y métrica).
  * Respaldo general: ifaddr (dependencia de zeroconf).
Los adaptadores descartados solo aparecen en el LOG, nunca en la interfaz.
"""
from __future__ import annotations

import ipaddress
import socket
import sys
import threading
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Optional

# Palabras que identifican adaptadores virtuales/VPN (sin distinguir
# mayúsculas, en alias o descripción).
VIRTUAL_KEYWORDS = (
    "vethernet", "hyper-v", "wsl", "default switch", "virtualbox", "vmware",
    "docker", "tailscale", "zerotier", "hamachi", "tap-windows", "wintun",
    "wireguard", "openvpn", "fortinet", "anyconnect", "npcap loopback",
    "loopback", "bluetooth",
    # equivalentes en Linux/macOS (desarrollo y pruebas)
    "vboxnet", "virbr", "veth", "br-", "tun", "utun", "lo",
)
# Familia Hyper-V: pueden ser la red REAL si tienen la puerta de enlace.
HYPERV_KEYWORDS = ("vethernet", "hyper-v")
# Nunca son la red del restaurante, tengan o no puerta de enlace.
HARD_VIRTUAL_KEYWORDS = (
    "wsl", "default switch", "virtualbox", "vmware", "docker", "tailscale",
    "zerotier", "hamachi", "tap-windows", "wintun", "wireguard", "openvpn",
    "fortinet", "anyconnect", "loopback", "bluetooth",
)

# IfType de Windows (ipifcons.h)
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

_LAN_NETWORKS = (ipaddress.IPv4Network("10.0.0.0/8"),
                 ipaddress.IPv4Network("172.16.0.0/12"),
                 ipaddress.IPv4Network("192.168.0.0/16"))


# ----------------------------------------------------------------------
# Modelos
# ----------------------------------------------------------------------

@dataclass
class RawIp:
    """Una IPv4 tal como la reporta el sistema (antes de filtrar)."""
    ip: str
    prefix: int = 24
    alias: str = ""
    description: str = ""
    if_type: Optional[int] = None
    up: bool = True
    # None = desconocido (respaldo sin información de rutas)
    has_gateway: Optional[bool] = None
    metric: Optional[int] = None


@dataclass
class AdapterIp:
    """IP REAL utilizable por los teléfonos."""
    ip: str
    prefix: int
    adapter_alias: str
    description: str
    has_default_gateway: bool
    route_metric: int
    kind: str                       # wifi | ethernet | other
    primary: bool = False           # la que se muestra en grande
    verified: bool = False          # una APK ya se conectó a esta IP
    bridged: bool = False           # Ethernet real puenteada por Hyper-V
    extra: dict = field(default_factory=dict)

    @property
    def kind_label(self) -> str:
        return KIND_LABELS.get(self.kind, "Red")

    def to_dict(self) -> dict:
        data = asdict(self)
        data.pop("extra", None)
        data["kindLabel"] = self.kind_label
        alias = self.adapter_alias.strip()
        generic = alias.lower() in ("", "wi-fi", "wifi", "ethernet", self.kind_label.lower())
        data["adapter"] = (self.description or alias) if generic else alias
        return data


# ----------------------------------------------------------------------
# Reglas
# ----------------------------------------------------------------------

def is_lan_ipv4(ip: str) -> bool:
    """IPv4 privada RFC 1918 (lo único que el teléfono puede alcanzar)."""
    try:
        addr = ipaddress.IPv4Address(str(ip).strip())
    except ValueError:
        return False
    return any(addr in net for net in _LAN_NETWORKS)


def ip_discard_reason(ip: str) -> str:
    """Motivo por el que una IP no sirve («» si sirve)."""
    try:
        addr = ipaddress.IPv4Address(str(ip).strip())
    except ValueError:
        return "no es IPv4"
    if addr.is_loopback:
        return "loopback"
    if addr.is_link_local:
        return "APIPA 169.254 (adaptador sin red)"
    if addr.is_unspecified or str(addr) == "255.255.255.255":
        return "dirección no válida"
    if addr.is_multicast:
        return "multicast"
    if addr in ipaddress.IPv4Network("100.64.0.0/10"):
        return "100.64 (Tailscale/CGNAT)"
    if not is_lan_ipv4(str(addr)):
        return "no es de red local privada"
    return ""


def _words(text: str) -> str:
    return f" {str(text or '').lower()} "


def virtual_reason(alias: str, description: str, if_type: Optional[int] = None) -> str:
    """«virtual (…)» si el adaptador es virtual/VPN, «» si es físico."""
    if if_type in _VIRTUAL_IF_TYPES:
        return f"virtual (tipo {if_type})"
    text = _words(f"{alias} {description}")
    for word in VIRTUAL_KEYWORDS:
        if word in ("lo", "tun", "veth", "br-", "utun"):
            # nombres cortos de Linux: solo al inicio del alias
            low = str(alias or "").lower()
            if low == word or (word != "lo" and low.startswith(word)) or \
                    (word == "lo" and low.startswith("lo") and low[2:].isdigit()):
                return f"virtual ({word})"
            continue
        if word in text:
            return f"virtual ({word})"
    return ""


def adapter_kind(alias: str = "", description: str = "",
                 if_type: Optional[int] = None) -> str:
    if if_type == IF_TYPE_WIFI:
        return "wifi"
    text = _words(f"{alias} {description}")
    if any(word in text for word in _WIFI_WORDS):
        return "wifi"
    if if_type == IF_TYPE_ETHERNET or any(word in text for word in _ETHERNET_WORDS):
        return "ethernet"
    return "other"


# ----------------------------------------------------------------------
# Selección
# ----------------------------------------------------------------------

def select(raw: list[RawIp], route_primary: str = "",
           verified: str = "") -> tuple[list[AdapterIp], list[dict]]:
    """Filtra y ordena. Devuelve (IP reales, descartadas con su motivo)."""
    real: list[AdapterIp] = []
    discarded: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        ip = str(item.ip or "").strip()
        name = item.alias or item.description or "?"
        if ip in seen:
            continue
        reason = ip_discard_reason(ip)
        if not reason and not item.up:
            reason = "adaptador desconectado"
        has_gw = item.has_gateway
        known_gw = has_gw is not None
        if not known_gw:
            has_gw = bool(route_primary) and ip == route_primary
        bridged = False
        if not reason:
            vreason = virtual_reason(item.alias, item.description, item.if_type)
            if vreason:
                text = _words(f"{item.alias} {item.description}")
                if known_gw and has_gw and any(w in text for w in HYPERV_KEYWORDS):
                    bridged = True          # red física puenteada (ver docstring)
                else:
                    reason = vreason
        if reason:
            discarded.append({"ip": ip, "adapter": name, "reason": reason})
            continue
        seen.add(ip)
        kind = adapter_kind(item.alias, item.description, item.if_type)
        if bridged:
            kind = "ethernet" if kind == "other" else kind
        real.append(AdapterIp(
            ip=ip, prefix=int(item.prefix or 24), adapter_alias=str(item.alias or ""),
            description=str(item.description or ""), has_default_gateway=bool(has_gw),
            route_metric=int(item.metric if item.metric is not None else 9999),
            kind=kind, bridged=bridged))

    if not real:
        _rescue(raw, route_primary, real, discarded, seen)

    def key(a: AdapterIp) -> tuple:
        return (a.ip != verified,                 # 1) verificada por una APK
                not a.has_default_gateway,        # 2) con puerta de enlace…
                a.ip != route_primary,            #    …la de la ruta principal
                a.route_metric,                   #    …y por métrica
                a.kind == "other")                # 3) WiFi/Ethernet primero

    real.sort(key=key)
    for a in real:
        a.verified = bool(verified) and a.ip == verified
    if real:
        real[0].primary = True
    return real, discarded


def _rescue(raw: list[RawIp], route_primary: str, real: list[AdapterIp],
            discarded: list[dict], seen: set) -> None:
    """Red de seguridad cuando el filtro estricto no dejó NINGUNA IP.

    a) Un adaptador con la PUERTA DE ENLACE de la PC y una IP privada válida
       es el camino real al módem aunque su nombre o tipo parezcan
       virtuales (drivers que se reportan como «virtuales», puentes). Nunca
       WSL, Default Switch, VPN, VirtualBox/VMware, Docker ni Bluetooth.
    b) La IP de la ruta principal de Windows si la lectura de adaptadores no
       la trajo (lectura incompleta): es la que usa la PC para salir.
    """
    by_ip = {str(r.ip or "").strip(): r for r in raw}
    for item in raw:
        ip = str(item.ip or "").strip()
        if ip in seen or ip_discard_reason(ip) or not item.up or item.has_gateway is not True:
            continue
        if item.if_type == IF_TYPE_LOOPBACK:
            continue
        text = _words(f"{item.alias} {item.description}")
        if any(w in text for w in HARD_VIRTUAL_KEYWORDS):
            continue
        seen.add(ip)
        discarded[:] = [d for d in discarded if d["ip"] != ip]
        kind = adapter_kind(item.alias, item.description, item.if_type)
        real.append(AdapterIp(
            ip=ip, prefix=int(item.prefix or 24), adapter_alias=str(item.alias or ""),
            description=str(item.description or ""), has_default_gateway=True,
            route_metric=int(item.metric if item.metric is not None else 9999),
            kind="ethernet" if kind == "other" else kind, bridged=True,
            extra={"rescued": "tiene la puerta de enlace de la PC"}))
    if real or not route_primary or ip_discard_reason(route_primary):
        return
    if route_primary in by_ip:
        return                      # se leyó y se descartó con motivo (p. ej. WSL)
    seen.add(route_primary)
    real.append(AdapterIp(
        ip=route_primary, prefix=24, adapter_alias="", description="",
        has_default_gateway=True, route_metric=9999, kind="other",
        extra={"rescued": "ruta principal de Windows (no salió en la lista de adaptadores)"}))


def no_network_hint(raw: list[RawIp]) -> str:
    """Por qué no hay IP utilizable, en palabras simples y SIN mostrar IP."""
    physical = [r for r in raw if ip_discard_reason(r.ip) != "loopback"
                and not virtual_reason(r.alias, r.description, r.if_type)]

    def name(r: RawIp) -> str:
        alias = str(r.alias or "").strip()
        desc = str(r.description or "").strip()
        return desc if (not alias or alias.lower() in ("ethernet", "wi-fi", "wifi")) and desc \
            else (alias or desc or "la tarjeta de red")

    for r in physical:
        if r.up and str(r.ip).startswith("169.254."):
            return (f"La tarjeta «{name(r)}» está conectada, pero el módem no le dio "
                    "dirección a esta PC (no respondió el DHCP). Desconecta y vuelve a "
                    "conectar el cable o reinicia el módem; si sigue igual, prueba otro "
                    "puerto del módem.")
    for r in physical:
        reason = ip_discard_reason(r.ip)
        if r.up and reason in ("no es de red local privada", "100.64 (Tailscale/CGNAT)"):
            return (f"La tarjeta «{name(r)}» recibió una dirección de internet y no una de "
                    "red local: el cable va a un equipo en modo puente (módem de fibra o "
                    "antena), distinto del que da el WiFi a los teléfonos. Conecta la PC "
                    "al mismo router que da el WiFi.")
    for r in physical:
        if not r.up:
            return (f"La tarjeta «{name(r)}» no tiene conexión. Revisa que el cable esté "
                    "bien conectado en la PC y en el módem (deben encender las luces del "
                    "puerto).")
    return ("No se encontró ninguna tarjeta WiFi o de cable con conexión. Revisa que el "
            "cable esté bien conectado en la PC y en el módem (deben encender las luces "
            "del puerto).")


# ----------------------------------------------------------------------
# Fuentes de datos
# ----------------------------------------------------------------------

def route_primary_ipv4() -> str:
    """IP de la ruta principal (UDP connect: no envía paquetes)."""
    for target in (("8.8.8.8", 80), ("10.255.255.255", 1)):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(target)
            ip = str(sock.getsockname()[0])
            if ip and not ip.startswith("0."):
                return ip
        except OSError:
            pass
        finally:
            sock.close()
    return ""


def _ifaddr_raw() -> list[RawIp]:
    out: list[RawIp] = []
    import ifaddr  # noqa: PLC0415 — dependencia de zeroconf

    for adapter in ifaddr.get_adapters():
        for ip in adapter.ips:
            if isinstance(ip.ip, str):
                nice = str(adapter.nice_name or "")
                name = str(adapter.name or "")
                if sys.platform.startswith("win"):
                    alias, desc = nice, ""         # en Windows nice_name = descripción
                else:
                    alias, desc = nice or name, ""
                out.append(RawIp(ip=ip.ip, prefix=int(ip.network_prefix or 24),
                                 alias=alias, description=desc))
    return out


def _linux_gateways() -> dict[str, int]:
    """Interfaces con ruta por defecto → métrica (/proc/net/route)."""
    gws: dict[str, int] = {}
    try:
        with open("/proc/net/route", encoding="ascii") as fh:
            next(fh, None)
            for line in fh:
                parts = line.split()
                if len(parts) >= 7 and parts[1] == "00000000":
                    try:
                        metric = int(parts[6])
                    except ValueError:
                        metric = 0
                    iface = parts[0]
                    gws[iface] = min(metric, gws.get(iface, metric))
    except OSError:
        pass
    return gws


def _linux_raw() -> list[RawIp]:
    gws = _linux_gateways()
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
    """(IPs del sistema, fuente). Nunca lanza: si todo falla, lista vacía."""
    sources: list[tuple[str, Callable[[], list[RawIp]]]] = []
    if sys.platform.startswith("win"):
        sources.append(("GetAdaptersAddresses", _windows_raw))
    elif sys.platform.startswith("linux"):
        sources.append(("ifaddr+/proc/net/route", _linux_raw))
    sources.append(("ifaddr", _ifaddr_raw))
    for name, fn in sources:
        try:
            return fn(), name
        except Exception as exc:  # noqa: BLE001
            _log().debug("Red: fuente %s falló: %s", name, exc)
    return [], "ninguna"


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


def _log_if_changed(real: list[AdapterIp], discarded: list[dict], source: str) -> None:
    global _last_logged
    key = (tuple(a.ip for a in real), tuple((d["ip"], d["adapter"]) for d in discarded))
    with _log_lock:
        if key == _last_logged:
            return
        _last_logged = key
    log = _log()
    if real:
        p = real[0]
        why = ("ya verificada por una APK" if p.verified else
               "tiene la puerta de enlace" if p.has_default_gateway else
               "adaptador físico sin puerta de enlace")
        if p.extra.get("rescued"):
            why = "usada como respaldo: " + p.extra["rescued"]
        log.info("Red: IP elegida %s (%s, %s) — %s [fuente %s]", p.ip, p.kind_label,
                 p.adapter_alias or p.description, why, source)
        for a in real[1:]:
            log.info("Red: otra IP real %s (%s, %s)", a.ip, a.kind_label,
                     a.adapter_alias or a.description)
    else:
        log.warning("Red: sin red local (ningún adaptador WiFi/Ethernet con IPv4 "
                    "privada) [fuente %s]", source)
    for d in discarded:
        log.info("Red: descartado: %s %s — %s", d["adapter"], d["ip"], d["reason"])


# IP verificada (a la que ya se conectó una APK) y última lectura en caché.
_state: dict[str, Any] = {"verified": "", "real": None, "discarded": [], "ts": 0.0,
                          "hint": ""}
_state_lock = threading.Lock()
CACHE_SECONDS = 4.0


def set_verified_ip(ip: str) -> None:
    with _state_lock:
        if _state["verified"] != (ip or ""):
            _state["verified"] = str(ip or "")
            _state["ts"] = 0.0          # recalcular con la nueva prioridad


def verified_ip() -> str:
    with _state_lock:
        return str(_state["verified"])


def real_ipv4_addresses(verified: Optional[str] = None,
                        raw: Optional[list[RawIp]] = None,
                        route_primary: Optional[str] = None,
                        log: bool = True) -> list[AdapterIp]:
    """LA función compartida: IP reales ordenadas (la principal primero).

    Sin argumentos lee el sistema (GetAdaptersAddresses en Windows) y usa la
    IP verificada guardada. Con ``raw``/``route_primary`` sirve para pruebas.
    """
    import time

    system = raw is None
    source = "datos dados"
    if verified is None:
        verified = verified_ip()
    if raw is None:
        raw, source = collect_raw()
    if route_primary is None:
        route_primary = route_primary_ipv4()
    real, discarded = select(raw, route_primary, verified)
    if system:
        hint = "" if real else no_network_hint(raw)
        with _state_lock:
            _state.update(real=list(real), discarded=list(discarded), ts=time.monotonic(),
                          hint=hint)
    if log:
        _log_if_changed(real, discarded, source)
        if not real:
            _log_raw_once(raw, route_primary, source)
    return real


_last_raw_logged: Optional[tuple] = None


def _log_raw_once(raw: list[RawIp], route_primary: str, source: str) -> None:
    """Sin red: deja en el log TODO lo que leyó el sistema (para soporte)."""
    global _last_raw_logged
    key = tuple((r.ip, r.alias, r.up, r.has_gateway) for r in raw) + (route_primary,)
    with _log_lock:
        if key == _last_raw_logged:
            return
        _last_raw_logged = key
    log = _log()
    log.warning("Red: diagnóstico — fuente %s, ruta principal %s, %d IPv4 leídas",
                source, route_primary or "(ninguna)", len(raw))
    for r in raw:
        log.warning("Red:   leído %r | %r | %s/%s tipo=%s activo=%s puerta=%s métrica=%s",
                    r.alias, r.description, r.ip, r.prefix, r.if_type, r.up,
                    r.has_gateway, r.metric)


def no_network_reason() -> str:
    """Texto para el panel cuando no hay red (vacío si hay)."""
    with _state_lock:
        return str(_state.get("hint") or "")


def current(max_age: float = CACHE_SECONDS) -> list[AdapterIp]:
    """Como real_ipv4_addresses() pero reutiliza una lectura de hace < max_age s."""
    import time

    with _state_lock:
        cached, ts = _state["real"], float(_state["ts"])
    if cached is not None and time.monotonic() - ts < max_age:
        return list(cached)
    return real_ipv4_addresses()


def last_discarded() -> list[dict]:
    with _state_lock:
        return list(_state["discarded"])


def real_ip_list(verified: Optional[str] = None) -> list[str]:
    return [a.ip for a in real_ipv4_addresses(verified)]


def is_real_ip(ip: str, max_age: float = CACHE_SECONDS) -> bool:
    return bool(ip) and any(a.ip == ip for a in current(max_age))


def clean_saved_verified(settings: Any, key: str = "comandas.verified_ip") -> str:
    """Al iniciar: borra la IP verificada guardada si no sirve.

    Se borra si no es IPv4 privada válida (127.x, 169.254.x, …) o si ahora
    pertenece a un adaptador VIRTUAL. Si simplemente no está (PC fuera de la
    red un momento) se conserva, pero solo tiene prioridad cuando vuelve a
    estar en un adaptador real. Devuelve la IP que queda («» si se borró).
    """
    try:
        saved = str(settings.get(key, "") or "").strip()
    except Exception:  # noqa: BLE001
        return ""
    if not saved:
        set_verified_ip("")
        return ""
    reason = ip_discard_reason(saved)
    if not reason:
        real_ipv4_addresses(verified=saved, log=True)
        for d in last_discarded():
            if d["ip"] == saved:
                reason = d["reason"]
                break
    if reason:
        _log().info("Red: IP verificada guardada %s borrada — %s", saved, reason)
        try:
            settings.set(key, "")
        except Exception:  # noqa: BLE001
            pass
        set_verified_ip("")
        return ""
    set_verified_ip(saved)
    return saved
