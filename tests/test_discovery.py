"""Detección automática (mDNS/DNS-SD) del servidor de comandas.

La mayoría de las pruebas usan un zeroconf SIMULADO (sin red). Al final hay
una prueba con zeroconf REAL sobre la interfaz de loopback: anuncia, la
busca con un navegador DNS-SD, la resuelve y verifica el retiro.
"""
from __future__ import annotations

import json
import socket
import time

import pytest

from app.core.network import discovery as d
from app.core.network.comanda_server import ComandaServer
from app.core.network.discovery import (
    SERVICE_TYPE,
    TXT_PROPERTIES,
    ServiceAdvertiser,
    instance_name,
    is_usable_ipv4,
    local_ipv4_addresses,
    numbered_name,
    wait_until,
)


@pytest.fixture()
def comandas(db, bus):
    from app.core.services.comanda_service import ComandaService

    return ComandaService(db, bus)


@pytest.fixture()
def catalog_svc(db, bus):
    from app.core.services.catalog_service import CatalogService

    return CatalogService(db, bus)


# ----------------------------------------------------------------------
# Dobles de prueba
# ----------------------------------------------------------------------

class FakeInfo:
    def __init__(self, port, name, server, addresses):
        self.type = SERVICE_TYPE
        self.name = f"{name}.{SERVICE_TYPE}"
        self.port = port
        self.server = server
        self.addresses = list(addresses)
        self.properties = dict(TXT_PROPERTIES)


class FakeZeroconf:
    """Registra las llamadas; `network` simula lo que otras PCs anuncian."""

    def __init__(self, registry, addresses, network=None, fail_register=None):
        self.registry = registry
        self.interfaces = list(addresses)
        self.network = network if network is not None else {}
        self.fail_register = fail_register
        self.registered = []
        self.unregistered = []
        self.closed = False
        registry.append(self)

    def get_service_info(self, type_, name, timeout):
        return self.network.get(name)

    def register_service(self, info, allow_name_change=False):
        assert allow_name_change is True
        if self.fail_register:
            raise self.fail_register
        self.registered.append(info)

    def unregister_service(self, info):
        self.unregistered.append(info)

    def close(self):
        self.closed = True


class Net:
    """Direcciones de red mutables (para simular cambios de WiFi)."""

    def __init__(self, addresses):
        self.addresses = list(addresses)

    def __call__(self):
        return list(self.addresses)


class FakeSettings(dict):
    def get(self, key, default=None):  # noqa: D401
        return super().get(key, default)

    def set(self, key, value):
        self[key] = value


def make_adv(settings=None, net=None, network=None, fail_register=None,
             factory_error=None, registry=None):
    registry = [] if registry is None else registry

    def factory(addresses):
        if factory_error is not None:
            raise factory_error
        return FakeZeroconf(registry, addresses, network, fail_register)

    if settings is None:
        settings = FakeSettings({"comandas.discovery_name": "Caja"})
    adv = ServiceAdvertiser(settings,
                            zeroconf_factory=factory,
                            service_info_factory=FakeInfo,
                            address_provider=net or Net(["192.168.1.50"]),
                            hostname="CAJA-PC", check_interval=60)
    return adv, registry


def live(registry):
    """Instancias con un servicio registrado que no se ha retirado."""
    return [z for z in registry if z.registered and not z.closed]


@pytest.fixture()
def adv_factory():
    created = []

    def build(**kw):
        adv, registry = make_adv(**kw)
        created.append(adv)
        return adv, registry

    yield build
    for adv in created:
        adv.shutdown(timeout=2)


# ----------------------------------------------------------------------
# Direcciones y nombres
# ----------------------------------------------------------------------

class TestAddresses:
    @pytest.mark.parametrize("ip", ["127.0.0.1", "0.0.0.0", "169.254.10.3",
                                    "8.8.8.8", "224.0.0.251", "no-ip", ""])
    def test_rejects_unusable(self, ip):
        assert is_usable_ipv4(ip) is False

    @pytest.mark.parametrize("ip", ["192.168.1.20", "10.0.0.5", "172.16.4.2"])
    def test_accepts_private_lan(self, ip):
        assert is_usable_ipv4(ip) is True

    @pytest.mark.parametrize("ip", ["100.64.0.1", "100.101.3.4"])
    def test_rejects_tailscale_cgnat(self, ip):
        assert is_usable_ipv4(ip) is False

    def test_addresses_come_from_real_adapters_only(self, monkeypatch):
        """El anuncio usa netinfo: sin virtuales, la principal primero."""
        from app.core.network import netinfo
        from app.core.network.netinfo import RawIp

        monkeypatch.setattr(netinfo, "collect_raw", lambda: ([
            RawIp("172.19.208.1", 20, "vEthernet (WSL)", "Hyper-V Virtual Ethernet Adapter",
                  6, True, False, 5000),
            RawIp("192.168.1.35", 24, "Wi-Fi", "Intel Wi-Fi 6 AX201", 71, True, True, 35),
            RawIp("127.0.0.1", 8, "Loopback Pseudo-Interface 1", "", 24),
        ], "prueba"))
        monkeypatch.setattr(netinfo, "route_primary_ipv4", lambda: "192.168.1.35")
        assert local_ipv4_addresses("") == ["192.168.1.35"]

    def test_disconnected_means_empty(self, monkeypatch):
        from app.core.network import netinfo
        from app.core.network.netinfo import RawIp

        monkeypatch.setattr(netinfo, "collect_raw", lambda: ([
            RawIp("169.254.0.21", 16, "Ethernet", "Realtek PCIe GbE", 6, True, False, 25),
            RawIp("127.0.0.1", 8, "lo", "")], "prueba"))
        monkeypatch.setattr(netinfo, "route_primary_ipv4", lambda: "")
        assert local_ipv4_addresses("") == []


class TestNames:
    def test_instance_name(self):
        assert instance_name("Caja") == "Restaurant Pro - Caja"
        # sin nombre configurado: el nombre de la PC (distinto en cada PC)
        assert instance_name("", hostname="DESKTOP-ABC12") == "Restaurant Pro - DESKTOP-ABC12"
        assert instance_name("", hostname="caja2.local") == "Restaurant Pro - caja2"
        assert instance_name("", hostname="") == "Restaurant Pro - Caja"
        assert instance_name("  Barra   1 ") == "Restaurant Pro - Barra 1"
        # los puntos romperían el nombre DNS-SD
        assert "." not in instance_name("Caja.Principal")
        assert len(instance_name("ñ" * 80).encode("utf-8")) <= 63

    def test_numbered_name_keeps_limit(self):
        assert numbered_name("Restaurant Pro - Caja", 1) == "Restaurant Pro - Caja"
        assert numbered_name("Restaurant Pro - Caja", 2) == "Restaurant Pro - Caja (2)"
        long = instance_name("x" * 80)
        assert len(numbered_name(long, 3).encode("utf-8")) <= 63
        assert numbered_name(long, 3).endswith(" (3)")

    def test_host_label_is_dns_safe(self):
        assert d.host_label("DESKTOP-ABC12") == "restaurantpro-desktop-abc12"
        assert d.host_label("Caja Ñandú.local") == "restaurantpro-caja-and"
        assert d.host_label("") == "restaurantpro-pc"


# ----------------------------------------------------------------------
# Anunciante
# ----------------------------------------------------------------------

class TestAdvertiser:
    def test_publish_registers_exact_service(self, adv_factory):
        adv, registry = adv_factory()
        adv.publish(5510)
        assert adv.wait_idle(5)
        assert len(registry) == 1
        zc = registry[0]
        assert zc.interfaces == ["192.168.1.50"]
        info = zc.registered[0]
        assert info.type == "_restaurantpro._tcp.local."
        assert info.name == "Restaurant Pro - Caja._restaurantpro._tcp.local."
        assert info.port == 5510
        assert info.addresses == ["192.168.1.50"]
        assert info.server == "restaurantpro-caja-pc.local."
        status = adv.status()
        assert status["state"] == "published"
        assert status["port"] == 5510 and status["name"] == "Restaurant Pro - Caja"

    def test_txt_is_exact_and_has_no_secrets(self, adv_factory):
        settings = FakeSettings({"comandas.token": "9876",
                                 "comandas.discovery_name": "Caja"})
        adv, registry = adv_factory(settings=settings)
        adv.publish(5510)
        adv.wait_idle(5)
        assert TXT_PROPERTIES == {"app": "restaurant-pro", "protocol": "2"}
        assert registry[0].registered[0].properties == \
            {"app": "restaurant-pro", "protocol": "2"}
        # el TXT de la implementación real tampoco lleva nada más
        info = d._default_service_info(5510, "Restaurant Pro - Caja",
                                       "restaurantpro-x.local.", ["192.168.1.50"])
        assert info.properties == {b"app": b"restaurant-pro", b"protocol": b"2"}
        assert b"9876" not in repr(info.properties).encode()

    def test_protocol_matches_server(self):
        from app.core.network.comanda_server import PROTOCOL_VERSION

        assert TXT_PROPERTIES["protocol"] == str(PROTOCOL_VERSION)

    def test_custom_name_from_settings(self, adv_factory):
        adv, registry = adv_factory(settings=FakeSettings(
            {"comandas.discovery_name": "Terraza"}))
        adv.publish(6000)
        adv.wait_idle(5)
        assert registry[0].registered[0].name.startswith("Restaurant Pro - Terraza.")

    def test_repeated_publish_does_not_duplicate(self, adv_factory):
        adv, registry = adv_factory()
        for _ in range(5):
            adv.publish(5510)
        adv.wait_idle(5)
        adv.refresh()
        time.sleep(0.1)
        adv.wait_idle(5)
        assert sum(len(z.registered) for z in registry) == 1
        assert len(live(registry)) == 1

    def test_port_change_reannounces(self, adv_factory):
        adv, registry = adv_factory()
        adv.publish(5510)
        adv.wait_idle(5)
        adv.publish(6123)
        adv.wait_idle(5)
        assert registry[0].unregistered and registry[0].closed
        assert [z.registered[0].port for z in live(registry)] == [6123]
        assert adv.status()["port"] == 6123

    def test_network_change_reannounces(self, adv_factory):
        net = Net(["192.168.1.50"])
        adv, registry = adv_factory(net=net)
        adv.publish(5510)
        adv.wait_idle(5)
        net.addresses = ["10.0.0.7"]          # se cambió de WiFi
        adv.refresh()
        assert wait_until(lambda: adv.status()["addresses"] == ["10.0.0.7"])
        assert registry[0].closed
        assert [z.interfaces for z in live(registry)] == [["10.0.0.7"]]

    def test_network_lost_and_back(self, adv_factory):
        net = Net(["192.168.1.50"])
        adv, registry = adv_factory(net=net)
        adv.publish(5510)
        adv.wait_idle(5)
        net.addresses = []
        adv.refresh()
        assert wait_until(lambda: adv.status()["state"] == "no_network")
        assert live(registry) == []
        net.addresses = ["192.168.1.50"]
        adv.refresh()
        assert wait_until(lambda: adv.status()["state"] == "published")
        assert len(live(registry)) == 1

    def test_periodic_check_detects_network_change(self):
        net = Net(["192.168.1.50"])
        registry: list = []
        adv = ServiceAdvertiser(FakeSettings(),
                                zeroconf_factory=lambda a: FakeZeroconf(registry, a),
                                service_info_factory=FakeInfo, address_provider=net,
                                hostname="pc", check_interval=0.05)
        try:
            adv.publish(5510)
            assert wait_until(lambda: adv.status()["state"] == "published")
            net.addresses = ["10.1.1.1"]      # sin llamar refresh()
            assert wait_until(lambda: adv.status()["addresses"] == ["10.1.1.1"])
        finally:
            adv.shutdown(timeout=2)
        assert all(z.closed for z in registry)

    def test_withdraw_and_shutdown_release_everything(self, adv_factory):
        adv, registry = adv_factory()
        adv.publish(5510)
        adv.wait_idle(5)
        worker = adv._thread
        assert worker is not None and worker.is_alive()
        adv.withdraw()
        zc = registry[0]
        assert zc.unregistered == zc.registered and zc.closed
        assert adv.status()["state"] == "off"
        # sin nada que anunciar el hilo termina solo (sin hilos ociosos)
        assert wait_until(lambda: not worker.is_alive(), 3)
        adv.shutdown(timeout=2)
        assert adv._thread is None
        # se puede volver a publicar después
        adv.publish(5510)
        adv.wait_idle(5)
        assert adv.status()["state"] == "published"

    def test_withdraw_without_publish_is_noop(self):
        adv, registry = make_adv()
        adv.withdraw()
        adv.shutdown()
        assert registry == []

    def test_disabled_setting_withdraws(self, adv_factory):
        settings = FakeSettings({"comandas.discovery": True})
        adv, registry = adv_factory(settings=settings)
        adv.publish(5510)
        adv.wait_idle(5)
        settings["comandas.discovery"] = False
        adv.publish(5510)
        adv.wait_idle(5)
        assert live(registry) == []
        assert adv.status()["state"] == "disabled"

    def test_env_kill_switch_only_for_real_zeroconf(self, monkeypatch):
        monkeypatch.setenv("RESTPRO_NO_MDNS", "1")
        assert ServiceAdvertiser(FakeSettings()).enabled() is False
        adv, _ = make_adv()
        assert adv.enabled() is True

    def test_duplicate_name_gets_number(self, adv_factory):
        other = FakeInfo(5510, "Restaurant Pro - Caja", "restaurantpro-barra.local.",
                         ["192.168.1.60"])
        adv, registry = adv_factory(network={other.name: other})
        adv.publish(5510)
        adv.wait_idle(5)
        assert registry[0].registered[0].name == \
            "Restaurant Pro - Caja (2)._restaurantpro._tcp.local."
        status = adv.status()
        assert status["duplicate"] is True and "Otra PC" in status["message"]

    def test_own_stale_record_is_not_duplicate(self, adv_factory):
        mine = FakeInfo(5510, "Restaurant Pro - Caja", "restaurantpro-caja-pc.local.",
                        ["192.168.1.50"])
        adv, registry = adv_factory(network={mine.name: mine})
        adv.publish(5510)
        adv.wait_idle(5)
        assert registry[0].registered[0].name.startswith("Restaurant Pro - Caja.")
        assert adv.status()["duplicate"] is False

    def test_register_error_is_reported_and_cleaned(self, adv_factory):
        adv, registry = adv_factory(fail_register=OSError("bloqueado por firewall"))
        adv.publish(5510)
        adv.wait_idle(5)
        status = adv.status()
        assert status["state"] == "error"
        assert "firewall" in status["message"] and "manual" in status["message"]
        assert registry[0].closed                 # sin fugas de sockets

    def test_missing_library_is_reported(self, adv_factory):
        adv, _ = adv_factory(factory_error=ImportError("No module named zeroconf"))
        adv.publish(5510)
        adv.wait_idle(5)
        status = adv.status()
        assert status["state"] == "unavailable"
        assert "zeroconf" in status["message"]

    def test_retries_after_error(self, adv_factory):
        adv, registry = adv_factory(fail_register=OSError("sin multicast"))
        adv.publish(5510)
        adv.wait_idle(5)
        assert adv.status()["state"] == "error"
        for z in registry:
            z.fail_register = None
        adv._factory = lambda a: FakeZeroconf(registry, a)
        adv.refresh()
        assert wait_until(lambda: adv.status()["state"] == "published")


# ----------------------------------------------------------------------
# Integración con el servidor de comandas
# ----------------------------------------------------------------------

class SpyAdvertiser:
    def __init__(self, server_ref=None, fail=False):
        self.calls: list = []
        self.listening_at_publish = None
        self.server_ref = server_ref
        self.fail = fail

    def publish(self, port):
        if self.server_ref is not None:
            self.listening_at_publish = self.server_ref[0].is_running()
            # el puerto YA acepta conexiones cuando se anuncia
            with socket.create_connection(("127.0.0.1", port), timeout=3):
                pass
        self.calls.append(("publish", port))
        if self.fail:
            raise RuntimeError("mDNS roto")

    def withdraw(self, wait=True, timeout=4.0):
        self.calls.append(("withdraw",))

    def shutdown(self, timeout=4.0):
        self.calls.append(("shutdown",))

    def status(self):
        return {"state": "published", "message": "ok", "name": "x", "port": 1,
                "addresses": []}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _ping(port: int) -> dict:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(b'{"action": "ping"}\n')
        buffer = b""
        while b"\n" not in buffer:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buffer += chunk
    return json.loads(buffer)


class TestServerIntegration:
    def test_publish_after_listen_with_configured_port(self, comandas, catalog_svc,
                                                       bus, settings):
        port = _free_port()
        settings.update({"comandas.enabled": True, "comandas.port": port})
        ref: list = []
        spy = SpyAdvertiser(ref)
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=spy)
        ref.append(server)
        try:
            assert server.start() is True
            assert spy.calls == [("publish", port)]
            assert spy.listening_at_publish is True
            assert server.discovery_status()["state"] == "published"
        finally:
            server.stop()
        assert spy.calls[-1] == ("withdraw",)

    def test_restart_with_new_port_reannounces(self, comandas, catalog_svc, bus,
                                               settings):
        p1, p2 = _free_port(), _free_port()
        settings.update({"comandas.enabled": True, "comandas.port": p1})
        spy = SpyAdvertiser()
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=spy)
        try:
            server.start()
            server.stop()
            settings.update({"comandas.port": p2})
            server.start()
            assert spy.calls == [("publish", p1), ("withdraw",), ("publish", p2)]
            assert _ping(p2)["ok"] is True
        finally:
            server.shutdown()
        assert spy.calls[-2:] == [("withdraw",), ("shutdown",)]

    def test_no_publish_when_listen_fails(self, comandas, catalog_svc, bus, settings):
        blocker = socket.socket()
        blocker.bind(("0.0.0.0", 0))
        blocker.listen(1)
        port = blocker.getsockname()[1]
        settings.update({"comandas.enabled": True, "comandas.port": port})
        spy = SpyAdvertiser()
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=spy)
        try:
            # Linux permite SO_REUSEADDR sobre un puerto en LISTEN solo si es
            # del mismo usuario y ambos lo piden; aquí el bloqueador no lo
            # pide, así que el servidor no puede escuchar.
            started = server.start()
            if started:
                pytest.skip("el sistema permitió compartir el puerto")
            assert spy.calls == []
        finally:
            server.stop()
            blocker.close()

    def test_disabled_server_does_not_publish(self, comandas, catalog_svc, bus,
                                              settings):
        settings.update({"comandas.enabled": False})
        spy = SpyAdvertiser()
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=spy)
        assert server.start() is False
        assert spy.calls == []

    def test_mdns_failure_keeps_tcp_server(self, comandas, catalog_svc, bus, settings):
        port = _free_port()
        settings.update({"comandas.enabled": True, "comandas.port": port})
        spy = SpyAdvertiser(fail=True)
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=spy)
        try:
            assert server.start() is True
            assert server.is_running()
            assert _ping(port)["ok"] is True       # conexión manual intacta
        finally:
            server.stop()

    def test_real_advertiser_errors_keep_tcp_server(self, comandas, catalog_svc, bus,
                                                    settings):
        port = _free_port()
        settings.update({"comandas.enabled": True, "comandas.port": port})
        adv, registry = make_adv(fail_register=OSError("multicast bloqueado"))
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=adv)
        try:
            assert server.start() is True
            adv.wait_idle(5)
            assert server.discovery_status()["state"] == "error"
            assert _ping(port)["ok"] is True
        finally:
            server.shutdown()
        assert all(z.closed for z in registry)

    def test_default_server_builds_advertiser(self, comandas, catalog_svc, bus,
                                              settings):
        server = ComandaServer(comandas, catalog_svc, bus, settings)
        assert isinstance(server.advertiser, ServiceAdvertiser)
        # en pruebas RESTPRO_NO_MDNS=1: nunca anuncia en la red real
        assert server.advertiser.enabled() is False


# ----------------------------------------------------------------------
# zeroconf REAL sobre loopback
# ----------------------------------------------------------------------

zeroconf = pytest.importorskip("zeroconf")


def _loopback_zc():
    return zeroconf.Zeroconf(interfaces=["127.0.0.1"],
                             ip_version=zeroconf.IPVersion.V4Only)


def _loopback_multicast_works() -> bool:
    """¿El sistema entrega multicast por 127.0.0.1? (algunos contenedores no)."""
    group, port = "224.0.0.251", _free_udp_port()
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        rx.bind(("", port))
        rx.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                      socket.inet_aton(group) + socket.inet_aton("127.0.0.1"))
        rx.settimeout(1.0)
        tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF,
                      socket.inet_aton("127.0.0.1"))
        tx.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        tx.sendto(b"rp", (group, port))
        return rx.recv(16) == b"rp"
    except OSError:
        return False
    finally:
        rx.close()
        tx.close()


def _free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_real_zeroconf_browse_resolve_and_goodbye():
    """Anuncio real: un navegador DNS-SD lo encuentra, lo resuelve con el
    puerto/TXT/IP correctos y ve el retiro al apagar."""
    if not _loopback_multicast_works():  # pragma: no cover
        pytest.skip("este equipo no entrega multicast por loopback")

    adv = ServiceAdvertiser(FakeSettings({"comandas.discovery_name": "Prueba"}),
                            zeroconf_factory=lambda a: _loopback_zc(),
                            address_provider=lambda: ["192.168.77.10"],
                            hostname="caja-test", check_interval=60)
    browser_zc = _loopback_zc()
    events: list = []

    class Listener:
        def add_service(self, zc, type_, name):
            events.append(("add", name))

        def update_service(self, zc, type_, name):
            pass

        def remove_service(self, zc, type_, name):
            events.append(("remove", name))

    browser = zeroconf.ServiceBrowser(browser_zc, SERVICE_TYPE, Listener())
    full = f"Restaurant Pro - Prueba.{SERVICE_TYPE}"
    try:
        adv.publish(5599)
        assert adv.wait_idle(15)
        assert adv.status()["state"] == "published", adv.status()
        assert wait_until(lambda: ("add", full) in events, 10)
        info = browser_zc.get_service_info(SERVICE_TYPE, full, 3000)
        assert info is not None
        assert info.port == 5599
        assert info.properties == {b"app": b"restaurant-pro", b"protocol": b"2"}
        assert info.parsed_addresses() == ["192.168.77.10"]
        assert info.server == "restaurantpro-caja-test.local."

        # segunda PC con el mismo nombre → se numera
        adv2 = ServiceAdvertiser(FakeSettings({"comandas.discovery_name": "Prueba"}),
                                 zeroconf_factory=lambda a: _loopback_zc(),
                                 address_provider=lambda: ["192.168.77.11"],
                                 hostname="barra-test", check_interval=60)
        try:
            adv2.publish(5600)
            assert adv2.wait_idle(15)
            assert adv2.status()["name"] == "Restaurant Pro - Prueba (2)"
        finally:
            adv2.shutdown()

        adv.shutdown()
        assert wait_until(lambda: ("remove", full) in events, 10)
    finally:
        browser.cancel()
        browser_zc.close()
        adv.shutdown()


# ----------------------------------------------------------------------
# Controlador QML (Configuración → Cocina / Red)
# ----------------------------------------------------------------------

class TestController:
    @pytest.fixture()
    def ctrl_ctx(self, db, bus, settings, tmp_path, comandas, catalog_svc):
        from app.context import ctx as app_ctx
        from app.context import init_context
        from app.core.backup import BackupManager
        from app.core.security import SecurityManager

        init_context(
            settings=settings, db=db, bus=bus,
            security=SecurityManager(tmp_path / "security.key"),
            backup=BackupManager(db_path=lambda: tmp_path / "t.db",
                                 backup_dir=lambda: tmp_path / "b", keep=3),
            printer=None, catalog=catalog_svc, inventory=None, shopping=None,
            alerts=None, sales=None, stats=None, comandas=comandas)
        adv, registry = make_adv(settings=settings)
        settings.update({"comandas.enabled": True, "comandas.port": _free_port()})
        server = ComandaServer(comandas, catalog_svc, bus, settings, advertiser=adv)
        app_ctx.comanda_server = server
        server.start()
        adv.wait_idle(5)
        yield app_ctx, adv, registry
        server.shutdown()
        app_ctx.comanda_server = None

    def test_network_cfg_exposes_status(self, ctrl_ctx):
        from app.bridge.controllers import ComandaController

        app_ctx, adv, _ = ctrl_ctx
        cfg = ComandaController(app_ctx).networkCfg
        assert cfg["discovery_enabled"] is True
        # sin nombre configurado → el de la PC (se muestra como sugerencia)
        assert cfg["discovery_name"] == ""
        assert cfg["discovery_default_name"] == d.default_label()
        assert cfg["discovery"]["state"] == "published"
        assert cfg["discovery"]["port"] == app_ctx.comanda_server.port
        assert "token" not in cfg["discovery"]

    def test_rename_and_disable_without_restarting_tcp(self, ctrl_ctx):
        from app.bridge.controllers import ComandaController

        app_ctx, adv, registry = ctrl_ctx
        ctrl = ComandaController(app_ctx)
        port = app_ctx.comanda_server.port
        res = ctrl.set_discovery(True, "Barra")
        assert res["ok"] is True and "Restaurant Pro - Barra" in res["message"]
        adv.wait_idle(5)
        assert [z.registered[0].name for z in live(registry)] == \
            ["Restaurant Pro - Barra._restaurantpro._tcp.local."]
        assert app_ctx.settings.get("comandas.discovery_name") == "Barra"

        res = ctrl.set_discovery(False, "Barra")
        assert res["ok"] is True
        assert "IP" in res["message"]            # recuerda la conexión manual
        adv.wait_idle(5)
        assert live(registry) == []
        assert ctrl.discovery_status()["state"] == "disabled"
        # el servidor TCP nunca se detuvo
        assert app_ctx.comanda_server.is_running()
        assert _ping(port)["ok"] is True
