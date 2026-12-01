"""Detección automática del servidor de comandas en la red local (mDNS/DNS-SD).

La PC anuncia el servicio ``_restaurantpro._tcp.local.`` para que Restaurant
Pro Móvil (APK) la encuentre sin escribir la IP. La conexión manual por IP y
puerto sigue funcionando igual: esto es solo un "letrero" en la red.

Qué se publica (y nada más):
    * nombre de instancia: «Restaurant Pro - <nombre de la caja>» (si no hay
      nombre configurado, el nombre de la PC: cada PC se distingue sola)
      (si otra PC ya lo usa se anuncia «… - Caja (2)», «(3)»…)
    * puerto TCP REAL del servidor de comandas (``comandas.port``)
    * solo las IPv4 REALES de la PC (WiFi/Ethernet; ver netinfo.py): nunca
      loopback, 169.254.x, 100.64.x ni adaptadores virtuales (WSL, Hyper-V…)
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
NETWORK_CHECK_SECONDS = 5.0
# Si entre dos revisiones pasó mucho más tiempo, la PC estuvo suspendida:
# se vuelve a anunciar desde cero (los teléfonos olvidaron el anuncio).
RESUME_GAP_SECONDS = 30.0
# Espera máxima al retirar el anuncio (paquetes de despedida) al cerrar.
WITHDRAW_TIMEOUT = 4.0
# Consulta previa para saber si otra PC ya usa el nombre (ms por nombre).
NAME_PROBE_MS = 1500
MAX_NAME_TRIES = 9

# ----------------------------------------------------------------------
# Direcciones: TODO sale de netinfo.real_ipv4_addresses() (una sola regla
# para panel, mDNS, broadcast y log). Los adaptadores virtuales (WSL,
# Hyper-V, Docker, VPN…) nunca se anuncian ni se muestran.
# ----------------------------------------------------------------------
from app.core.network.netinfo import (  # noqa: E402
    KIND_LABELS,
    adapter_kind,
    real_ipv4_addresses,
)


def is_usable_ipv4(ip: str) -> bool:
    """IPv4 privada RFC 1918 utilizable (sin 127.x, 169.254.x, 100.64.x…)."""
    from app.core.network.netinfo import ip_discard_reason  # noqa: PLC0415

    return not ip_discard_reason(ip)


def local_ipv4_details(verified: Optional[str] = None) -> list[dict]:
    """IP REALES de esta PC como diccionarios para la interfaz."""
    return [a.to_dict() for a in real_ipv4_addresses(verified)]


def local_ipv4_addresses(verified: Optional[str] = None) -> list[str]:
    """IP REALES a anunciar, la principal primero (vacía = sin red local)."""
    return [a.ip for a in real_ipv4_addresses(verified)]


# ----------------------------------------------------------------------
# Nombres
# ----------------------------------------------------------------------

def default_label(hostname: Optional[str] = None) -> str:
    """Nombre por defecto: el de la PC (DESKTOP-ABC12); «Caja» si no hay."""
    try:
        raw = hostname if hostname is not None else socket.gethostname()
    except Exception:  # noqa: BLE001
        raw = ""
    raw = str(raw or "").split(".")[0]
    raw = re.sub(r"[\x00-\x1f\x7f]", "", raw).strip()
    return raw or DEFAULT_LABEL


def instance_name(label: str = "", hostname: Optional[str] = None) -> str:
    """«Restaurant Pro - <nombre>»: máx. 63 bytes UTF-8, sin puntos ni control.

    Sin nombre configurado se usa el nombre de la PC (estable y distinto en
    cada PC); si otra PC ya usa el mismo, se anuncia «… (2)».
    """
    clean = re.sub(r"[\x00-\x1f\x7f]", "", str(label or "")).replace(".", " ")
    clean = re.sub(r"\s+", " ", clean).strip() or default_label(hostname)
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
        self._force = False             # reanudación: re-anunciar desde cero
        self._last_check = time.monotonic()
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
        return str(value or "").strip() or default_label(self._hostname)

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

    def refresh(self, force: bool = False) -> None:
        """Revisar la red ya; ``force`` re-anuncia aunque nada cambie
        (al volver de suspensión los teléfonos olvidaron el anuncio)."""
        if force:
            with self._lock:
                self._force = True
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
            now = time.monotonic()
            if now - self._last_check > max(RESUME_GAP_SECONDS, self._interval * 4):
                _log().info("mDNS: la PC volvió de suspensión; se anuncia de nuevo.")
                with self._lock:
                    self._force = True
            self._last_check = now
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

            name = instance_name(self.label(), self._hostname)
            key = (int(port), tuple(addresses), name)
            with self._lock:
                force, self._force = self._force, False
            if key == self._published_key and not force:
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
