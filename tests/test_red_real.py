"""Red automática (§7 del encargo): solo IP REALES, puertos 5510–5515, mDNS.

Todas las redes son SIMULADAS (adaptadores falsos con los mismos datos que
devuelve GetAdaptersAddresses en Windows). La prueba con teléfonos reales
queda pendiente y está documentada en docs/DESCUBRIMIENTO_MDNS.md.
"""
from __future__ import annotations

import json
import logging
import socket
import threading

import pytest

from app.core.network import comanda_server as cs
from app.core.network import netinfo
from app.core.network.discovery import ServiceAdvertiser, wait_until
from app.core.network.netinfo import RawIp, real_ipv4_addresses, select

# Adaptadores tal como los reporta Windows (alias, descripción, IfType,
# activo, puerta de enlace, métrica)
WIFI_35 = RawIp("192.168.1.35", 24, "Wi-Fi", "Intel(R) Wi-Fi 6 AX201 160MHz", 71, True, True, 35)
WIFI_60 = RawIp("192.168.1.60", 24, "Wi-Fi", "Intel(R) Wi-Fi 6 AX201 160MHz", 71, True, True, 35)
WSL = RawIp("172.19.208.1", 20, "vEthernet (WSL)", "Hyper-V Virtual Ethernet Adapter",
            6, True, False, 5000)
DEFAULT_SWITCH = RawIp("172.30.96.1", 20, "vEthernet (Default Switch)",
                       "Hyper-V Virtual Ethernet Adapter #2", 6, True, False, 5000)
LOOPBACK = RawIp("127.0.0.1", 8, "Loopback Pseudo-Interface 1",
                 "Software Loopback Interface 1", 24, True, False, 75)
ETH_10 = RawIp("10.0.0.20", 24, "Ethernet", "Intel(R) Ethernet Connection I219-V",
               6, True, True, 10)
WIFI_40 = RawIp("192.168.0.40", 24, "Wi-Fi", "Realtek RTL8822CE 802.11ac PCIe Adapter",
                71, True, True, 50)


def ips(items, primary="", verified=""):
    real, _ = select(items, primary, verified)
    return [a.ip for a in real]


@pytest.fixture(autouse=True)
def _reset_netinfo():
    netinfo.set_verified_ip("")
    netinfo._state.update(real=None, discarded=[], ts=0.0)
    netinfo._last_logged = None
    netinfo._last_raw_logged = None
    yield
    netinfo.set_verified_ip("")
    netinfo._state.update(real=None, discarded=[], ts=0.0)


def fake_system(monkeypatch, items, primary=""):
    box = {"items": list(items), "primary": primary}
    monkeypatch.setattr(netinfo, "collect_raw", lambda: (list(box["items"]), "simulada"))
    monkeypatch.setattr(netinfo, "route_primary_ipv4", lambda: box["primary"])
    return box


# ----------------------------------------------------------------------
# §7: IP reales
# ----------------------------------------------------------------------

class TestRealAddresses:
    def test_wifi_plus_wsl_plus_default_switch(self):
        real, discarded = select([WSL, WIFI_35, DEFAULT_SWITCH], "192.168.1.35")
        assert [a.ip for a in real] == ["192.168.1.35"]
        a = real[0]
        assert (a.prefix, a.adapter_alias, a.kind, a.has_default_gateway, a.route_metric) == \
            (24, "Wi-Fi", "wifi", True, 35)
        assert a.primary is True
        assert {d["ip"] for d in discarded} == {"172.19.208.1", "172.30.96.1"}
        assert all("virtual" in d["reason"] for d in discarded)

    def test_panel_label_shows_the_card_name_for_generic_aliases(self):
        real, _ = select([RawIp("192.168.1.35", 24, "Wi-Fi", "Intel(R) Wi-Fi 6 AX201", 71,
                                True, True, 35),
                          RawIp("10.0.0.20", 24, "Ethernet 2", "Realtek PCIe GbE", 6,
                                True, False, 25)], "192.168.1.35", "")
        labels = {a.ip: a.to_dict()["adapter"] for a in real}
        assert labels == {"192.168.1.35": "Intel(R) Wi-Fi 6 AX201", "10.0.0.20": "Ethernet 2"}

    def test_wsl_is_discarded_even_if_the_os_route_points_to_it(self):
        # nunca se usa una IP virtual aunque la consulta UDP la devuelva
        assert ips([WSL, WIFI_35], primary="172.19.208.1") == ["192.168.1.35"]

    def test_ethernet_and_wifi_both_ordered_by_metric(self):
        assert ips([WIFI_40, ETH_10]) == ["10.0.0.20", "192.168.0.40"]
        real, _ = select([WIFI_40, ETH_10], "")
        assert [a.kind for a in real] == ["ethernet", "wifi"]

    def test_route_primary_wins_among_gateway_adapters(self):
        assert ips([WIFI_40, ETH_10], primary="192.168.0.40") == \
            ["192.168.0.40", "10.0.0.20"]

    def test_real_172_network_is_kept(self):
        wifi = RawIp("172.20.1.3", 16, "Wi-Fi", "Intel Wi-Fi 6", 71, True, True, 40)
        assert ips([wifi, WSL]) == ["172.20.1.3"]

    def test_only_virtual_and_loopback_means_no_network(self):
        assert ips([WSL, LOOPBACK]) == []

    @pytest.mark.parametrize("raw", [
        RawIp("169.254.3.3", 16, "Ethernet 2", "Realtek USB GbE", 6, True, False, 25),
        RawIp("127.0.0.1", 8, "Wi-Fi", "Intel Wi-Fi", 71),
        RawIp("100.101.1.2", 32, "Tailscale", "Tailscale Tunnel", 53, True, False, 5),
        RawIp("100.64.0.9", 24, "Wi-Fi", "Intel Wi-Fi", 71),
        RawIp("10.8.0.6", 24, "OpenVPN TAP-Windows6", "TAP-Windows Adapter V9", 6),
        RawIp("10.6.0.2", 32, "WireGuard", "WireGuard Tunnel", 53),
        RawIp("192.168.196.5", 24, "ZeroTier One", "ZeroTier Virtual Port", 6),
        RawIp("25.10.1.2", 8, "Hamachi", "LogMeIn Hamachi Virtual Ethernet Adapter", 6),
        RawIp("10.212.134.200", 24, "Ethernet 3", "Fortinet SSL VPN Virtual Ethernet Adapter", 6),
        RawIp("10.10.10.10", 24, "Ethernet 4", "Cisco AnyConnect Secure Mobility Client", 6),
        RawIp("192.168.56.1", 24, "Ethernet 5", "VirtualBox Host-Only Ethernet Adapter", 6),
        RawIp("192.168.222.1", 24, "VMware Network Adapter VMnet8", "VMware Virtual Ethernet", 6),
        RawIp("172.17.0.1", 16, "vEthernet (Docker)", "Hyper-V Virtual Ethernet Adapter", 6),
        RawIp("10.0.75.1", 24, "Npcap Loopback Adapter", "Npcap Loopback Adapter", 6),
        RawIp("192.168.44.1", 24, "Conexión de red Bluetooth", "Bluetooth Device (PAN)", 6),
        RawIp("192.168.1.90", 24, "Ethernet", "Realtek PCIe GbE", 6, False, True, 10),  # caído
        RawIp("8.8.4.4", 24, "Ethernet", "Intel I219", 6, True, True, 10),            # pública
        RawIp("0.0.0.0", 0, "Ethernet", "Intel I219", 6),
        RawIp("224.0.0.251", 0, "Ethernet", "Intel I219", 6),
        RawIp("192.168.1.91", 24, "Mi red", "Algo", 53),                              # IfType virtual
    ])
    def test_never_used(self, raw):
        real, discarded = select([raw, WIFI_35], "192.168.1.35")
        assert [a.ip for a in real] == ["192.168.1.35"]
        assert discarded and discarded[0]["ip"] == raw.ip

    def test_verified_ip_has_priority(self):
        assert ips([ETH_10, WIFI_40], verified="192.168.0.40") == \
            ["192.168.0.40", "10.0.0.20"]
        real, _ = select([ETH_10, WIFI_40], "", "192.168.0.40")
        assert real[0].verified is True and real[0].primary is True

    def test_verified_ip_ignored_when_it_is_virtual_or_gone(self):
        assert ips([WSL, WIFI_35], verified="172.19.208.1") == ["192.168.1.35"]
        assert ips([WIFI_35], verified="192.168.7.7") == ["192.168.1.35"]

    def test_physical_without_gateway_comes_after_gateway_adapters(self):
        lan = RawIp("192.168.10.2", 24, "Ethernet 2", "Realtek PCIe GbE", 6, True, False, 5)
        assert ips([lan, WIFI_35]) == ["192.168.1.35", "192.168.10.2"]

    def test_hyperv_external_switch_with_the_gateway_is_the_real_network(self):
        # Conmutador «Externo» de Hyper-V: la Ethernet física queda detrás de
        # un vEthernet que TIENE la puerta de enlace del equipo.
        ext = RawIp("192.168.0.15", 24, "vEthernet (Externo)",
                    "Hyper-V Virtual Ethernet Adapter #3", 6, True, True, 15)
        real, _ = select([ext, WSL], "192.168.0.15")
        assert [a.ip for a in real] == ["192.168.0.15"]
        assert real[0].bridged and real[0].kind == "ethernet"

    def test_kind_labels(self):
        real, _ = select([ETH_10, WIFI_40], "")
        assert [a.to_dict()["kindLabel"] for a in real] == ["Ethernet", "Wi-Fi"]

    def test_fallback_source_without_gateway_info_uses_route(self):
        # respaldo (ifaddr): sin datos de puerta de enlace → la de la ruta
        a = RawIp("192.168.1.35", 24, "Intel(R) Wi-Fi 6 AX201", "")
        b = RawIp("10.0.0.20", 24, "Realtek PCIe GbE Family Controller", "")
        assert ips([b, a], primary="192.168.1.35") == ["192.168.1.35", "10.0.0.20"]

    def test_discarded_only_in_log(self, monkeypatch, caplog):
        fake_system(monkeypatch, [WSL, WIFI_35, DEFAULT_SWITCH], "192.168.1.35")
        with caplog.at_level(logging.INFO):
            monkeypatch.setattr(netinfo, "_log", lambda: logging.getLogger("t"))
            real = real_ipv4_addresses()
        assert [a.ip for a in real] == ["192.168.1.35"]
        text = caplog.text
        assert "descartado: vEthernet (WSL) 172.19.208.1 — virtual" in text
        assert "IP elegida 192.168.1.35 (Wi-Fi" in text

    def test_panel_and_broadcast_never_see_virtual(self, monkeypatch):
        from app.core.network import broadcast as bc
        from app.core.network.discovery import local_ipv4_details

        fake_system(monkeypatch, [WSL, WIFI_35, DEFAULT_SWITCH, LOOPBACK], "192.168.1.35")
        assert [d["ip"] for d in local_ipv4_details()] == ["192.168.1.35"]
        r = bc.BroadcastResponder(None, force_enabled=True, udp_port=0)
        # la petición llega por el adaptador de WSL: igual se responde la real
        monkeypatch.setattr(bc, "local_ip_towards", lambda ip: "172.19.208.1")
        reply = json.loads(r.handle(b"RESTAURANT_PRO_DISCOVER", ("172.19.208.5", 1)))
        assert reply["ip"] == "192.168.1.35" and reply["ips"] == ["192.168.1.35"]

    def test_broadcast_silent_without_real_network(self, monkeypatch):
        from app.core.network import broadcast as bc

        fake_system(monkeypatch, [WSL, LOOPBACK])
        r = bc.BroadcastResponder(None, force_enabled=True, udp_port=0)
        assert r.handle(b"RESTAURANT_PRO_DISCOVER", ("192.168.1.23", 1)) is None


class TestNoNetworkHelp:
    """Sin IP utilizable: red de seguridad y explicación sin mostrar IP."""

    def test_gateway_adapter_reported_as_virtual_type_is_rescued(self):
        odd = RawIp("192.168.1.50", 24, "Ethernet", "Realtek PCIe GbE", 53, True, True, 25)
        real, discarded = select([odd, WSL, LOOPBACK], "192.168.1.50")
        assert [a.ip for a in real] == ["192.168.1.50"]
        assert real[0].kind == "ethernet" and real[0].primary
        assert all(d["ip"] != "192.168.1.50" for d in discarded)

    def test_rescue_never_uses_wsl_vpn_or_gatewayless(self):
        vpn = RawIp("10.6.0.2", 24, "WireGuard", "WireGuard Tunnel", 53, True, True, 5)
        assert ips([vpn, WSL, LOOPBACK], "10.6.0.2") == []
        assert ips([WSL, LOOPBACK], "172.19.208.1") == []      # ruta hacia WSL: no

    def test_route_primary_missing_from_adapter_list_is_used(self):
        real, _ = select([LOOPBACK], "192.168.1.70")
        assert [a.ip for a in real] == ["192.168.1.70"]
        assert select([LOOPBACK], "169.254.2.2")[0] == []
        assert select([LOOPBACK], "8.8.8.8")[0] == []

    def test_hint_dhcp_failed(self):
        apipa = RawIp("169.254.10.4", 16, "Ethernet", "Realtek PCIe GbE Family Controller",
                      6, True, False, 25)
        text = netinfo.no_network_hint([apipa, WSL, LOOPBACK])
        assert "Realtek PCIe GbE Family Controller" in text and "DHCP" in text
        assert "169.254" not in text and "172.19" not in text

    def test_hint_bridge_mode_public_or_cgnat(self):
        for ip in ("201.141.5.9", "100.70.3.2"):
            pub = RawIp(ip, 24, "Ethernet", "Intel I219-V", 6, True, True, 10)
            text = netinfo.no_network_hint([pub, LOOPBACK])
            assert "modo puente" in text and ip not in text

    def test_hint_cable_unplugged_and_nothing(self):
        down = RawIp("192.168.1.9", 24, "Ethernet", "Intel I219-V", 6, False, False, 10)
        assert "no tiene conexión" in netinfo.no_network_hint([down, WSL])
        text = netinfo.no_network_hint([WSL, LOOPBACK])
        assert "ninguna tarjeta" in text and "WSL" not in text

    def test_panel_receives_hint(self, monkeypatch):
        apipa = RawIp("169.254.10.4", 16, "Ethernet", "Realtek PCIe GbE", 6, True, False, 25)
        fake_system(monkeypatch, [apipa, WSL, LOOPBACK], "")
        assert real_ipv4_addresses() == []
        assert "DHCP" in netinfo.no_network_reason()
        fake_system(monkeypatch, [WIFI_35], "192.168.1.35")
        assert real_ipv4_addresses() and netinfo.no_network_reason() == ""

    def test_no_network_logs_everything_read(self, monkeypatch, caplog):
        apipa = RawIp("169.254.10.4", 16, "Ethernet", "Realtek PCIe GbE", 6, True, False, 25)
        fake_system(monkeypatch, [apipa, WSL], "")
        with caplog.at_level(logging.INFO):
            real_ipv4_addresses()
        text = caplog.text
        assert "diagnóstico" in text and "169.254.10.4" in text and "vEthernet (WSL)" in text


class TestSavedVerifiedIp:
    class S(dict):
        def get(self, k, d=None):
            return super().get(k, d)

        def set(self, k, v, save=True):
            self[k] = v

    def test_saved_virtual_ip_is_cleared_at_startup(self, monkeypatch):
        fake_system(monkeypatch, [WSL, WIFI_35], "192.168.1.35")
        s = self.S({"comandas.verified_ip": "172.19.208.1"})
        assert netinfo.clean_saved_verified(s) == ""
        assert s["comandas.verified_ip"] == "" and netinfo.verified_ip() == ""

    @pytest.mark.parametrize("bad", ["127.0.0.1", "169.254.1.1", "100.100.1.1", "basura"])
    def test_saved_invalid_ip_is_cleared(self, monkeypatch, bad):
        fake_system(monkeypatch, [WIFI_35], "192.168.1.35")
        s = self.S({"comandas.verified_ip": bad})
        assert netinfo.clean_saved_verified(s) == "" and s["comandas.verified_ip"] == ""

    def test_saved_real_ip_is_kept_and_has_priority(self, monkeypatch):
        fake_system(monkeypatch, [ETH_10, WIFI_40])
        s = self.S({"comandas.verified_ip": "192.168.0.40"})
        assert netinfo.clean_saved_verified(s) == "192.168.0.40"
        assert [a.ip for a in real_ipv4_addresses()] == ["192.168.0.40", "10.0.0.20"]

    def test_server_clears_virtual_on_construction(self, monkeypatch):
        fake_system(monkeypatch, [WSL, WIFI_35], "192.168.1.35")
        s = self.S({"comandas.verified_ip": "172.19.208.1", "comandas.port": 5510})
        cs.ComandaServer(None, None, None, s, advertiser=_Adv(), broadcast=_NoBroadcast())
        assert s["comandas.verified_ip"] == ""

    def test_connection_to_real_ip_is_remembered_virtual_is_not(self, monkeypatch):
        fake_system(monkeypatch, [WSL, ETH_10, WIFI_40])
        s = self.S({"comandas.port": 5510})
        adv = _Adv()
        server = cs.ComandaServer(None, None, None, s, advertiser=adv, broadcast=_NoBroadcast())
        server._remember_verified_ip("172.19.208.1")
        assert s.get("comandas.verified_ip", "") == "" and server.confirmed_ip == ""
        server._remember_verified_ip("192.168.0.40")
        assert s["comandas.verified_ip"] == "192.168.0.40"
        assert server.confirmed_ip == "192.168.0.40"
        assert ("refresh",) in adv.calls                 # mDNS: esta IP primero
        assert cs.best_lan_ip() == "192.168.0.40"


# ----------------------------------------------------------------------
# Cambio de IP sin reiniciar + mDNS solo con IP reales
# ----------------------------------------------------------------------

class _Zc:
    def __init__(self, registry, interfaces):
        self.interfaces = list(interfaces)
        self.registered, self.closed = [], False
        registry.append(self)

    def get_service_info(self, *a):
        return None

    def register_service(self, info, allow_name_change=False):
        self.registered.append(info)

    def unregister_service(self, info):
        pass

    def close(self):
        self.closed = True


class _Info:
    def __init__(self, port, name, server, addresses):
        self.name = f"{name}._restaurantpro._tcp.local."
        self.port, self.server, self.addresses = port, server, list(addresses)


class _S(dict):
    def get(self, k, d=None):
        return super().get(k, d)


def _adv(registry, **kw):
    return ServiceAdvertiser(_S({"comandas.discovery_name": "Caja"}),
                             zeroconf_factory=lambda a: _Zc(registry, a),
                             service_info_factory=_Info, hostname="CAJA-PC",
                             check_interval=kw.pop("check_interval", 60), **kw)


class TestMdnsRealOnly:
    def test_default_provider_uses_only_real_ips(self, monkeypatch):
        fake_system(monkeypatch, [WSL, ETH_10, WIFI_40, DEFAULT_SWITCH])
        registry = []
        adv = _adv(registry)
        adv.publish(5510)
        assert adv.wait_idle(5)
        zc = registry[-1]
        assert zc.interfaces == ["10.0.0.20", "192.168.0.40"]   # nunca InterfaceChoice.All
        assert zc.registered[0].addresses == ["10.0.0.20", "192.168.0.40"]
        adv.shutdown()

    def test_no_real_network_means_no_mdns(self, monkeypatch):
        fake_system(monkeypatch, [WSL, LOOPBACK])
        registry = []
        adv = _adv(registry)
        adv.publish(5510)
        assert adv.wait_idle(5)
        assert registry == [] and adv.status()["state"] == "no_network"
        adv.shutdown()

    def test_ip_change_35_to_60_updates_without_restart(self, monkeypatch):
        box = fake_system(monkeypatch, [WIFI_35, WSL], "192.168.1.35")
        registry = []
        adv = _adv(registry, check_interval=0.1)
        adv.publish(5510)
        assert wait_until(lambda: adv.status()["state"] == "published", 5)
        assert adv.status()["addresses"] == ["192.168.1.35"]
        box["items"], box["primary"] = [WIFI_60, WSL], "192.168.1.60"
        netinfo._state["ts"] = 0.0
        assert wait_until(lambda: adv.status()["addresses"] == ["192.168.1.60"], 5)
        live = [z for z in registry if z.registered and not z.closed]
        assert len(live) == 1 and live[0].registered[0].addresses == ["192.168.1.60"]
        adv.shutdown()

    def test_resume_from_sleep_reannounces(self, monkeypatch):
        fake_system(monkeypatch, [WIFI_35], "192.168.1.35")
        registry = []
        adv = _adv(registry, check_interval=0.1)
        adv.publish(5510)
        assert wait_until(lambda: adv.status()["state"] == "published", 5)
        before = len(registry)
        adv._last_check -= 3600                     # simula 1 h suspendida
        assert wait_until(lambda: len(registry) > before, 5)
        assert len([z for z in registry if not z.closed]) == 1      # sin duplicados
        adv.shutdown()

    def test_refresh_force(self, monkeypatch):
        fake_system(monkeypatch, [WIFI_35], "192.168.1.35")
        registry = []
        adv = _adv(registry)
        adv.publish(5510)
        adv.wait_idle(5)
        adv.refresh()
        adv.wait_idle(5)
        assert len(registry) == 1                   # sin cambios: no re-anuncia
        adv.refresh(force=True)
        assert wait_until(lambda: len(registry) == 2, 5)
        adv.shutdown()

    def test_name_falls_back_to_hostname(self):
        registry = []
        adv = ServiceAdvertiser(_S(), zeroconf_factory=lambda a: _Zc(registry, a),
                                service_info_factory=_Info, hostname="DESKTOP-ABC12",
                                address_provider=lambda: ["192.168.1.35"], check_interval=60)
        adv.publish(5510)
        adv.wait_idle(5)
        assert registry[0].registered[0].name == \
            "Restaurant Pro - DESKTOP-ABC12._restaurantpro._tcp.local."
        adv.shutdown()

    def test_check_interval_is_5_seconds(self):
        from app.core.network import discovery

        assert discovery.NETWORK_CHECK_SECONDS == 5.0


# ----------------------------------------------------------------------
# §7: puertos 5510 → 5511 … 5515
# ----------------------------------------------------------------------

class _Adv:
    def __init__(self):
        self.calls = []

    def publish(self, port):
        self.calls.append(("publish", port))

    def withdraw(self, *a, **k):
        self.calls.append(("withdraw",))

    def refresh(self, *a, **k):
        self.calls.append(("refresh",))

    def status(self):
        return {"state": "off", "message": "", "name": "", "port": 0, "addresses": []}

    def shutdown(self, *a, **k):
        pass


class _NoBroadcast:
    def start(self):
        return True

    def stop(self):
        pass

    def status(self):
        return {"state": "off", "message": "", "port": 0}


class _Settings(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def set(self, k, v, save=True):
        self[k] = v


def _server(settings=None, **values):
    settings = settings or _Settings({"comandas.enabled": True, "comandas.port": 5510,
                                      **values})
    return cs.ComandaServer(None, None, None, settings, advertiser=_Adv(),
                            broadcast=_NoBroadcast()), settings


class FakeBinder:
    """Simula qué puertos están ocupados (y con qué error)."""

    def __init__(self, busy=None):
        self.busy = dict(busy or {})          # puerto → errno/winerror
        self.tried = []

    def __call__(self, port):
        self.tried.append(port)
        if port in self.busy:
            exc = OSError(self.busy[port], "ocupado")
            exc.winerror = self.busy[port]
            raise exc
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        sock.settimeout(0.2)
        return sock


@pytest.fixture()
def binder(monkeypatch):
    def make(busy=None, own=()):
        b = FakeBinder(busy)
        monkeypatch.setattr(cs.ComandaServer, "_bind", staticmethod(b))
        monkeypatch.setattr(cs, "probe_restaurant_pro", lambda port, token="", **k: port in own)
        monkeypatch.setattr(cs, "bring_other_window_to_front", lambda: True)
        return b
    return make


class TestPorts:
    def test_candidates_never_random(self):
        assert cs.candidate_ports(5510) == [5510, 5511, 5512, 5513, 5514, 5515]
        assert cs.candidate_ports(6000) == [6000, 5510, 5511, 5512, 5513, 5514, 5515]
        assert cs.candidate_ports(0) == [5510, 5511, 5512, 5513, 5514, 5515]
        assert cs.candidate_ports(80) == [5510, 5511, 5512, 5513, 5514, 5515]

    def test_free_uses_5510(self, binder):
        b = binder()
        server, settings = _server()
        try:
            assert server.start() and server.port == 5510 and server.port_notice == ""
        finally:
            server.stop()

    def test_busy_goes_to_5511(self, binder):
        binder({5510: 10048})
        server, settings = _server()
        try:
            assert server.start() and server.port == 5511
            assert server.port_notice == cs.port_notice(5510, 5511)
            assert server.advertiser.calls[0] == ("publish", 5511)   # mDNS: puerto real
        finally:
            server.stop()

    def test_two_busy_goes_to_5512_with_exact_warning(self, binder):
        binder({5510: 10048, 5511: 98})
        server, settings = _server()
        try:
            assert server.start() and server.port == 5512
            assert server.port_notice == (
                "El puerto 5510 está ocupado por otro programa. Restaurant Pro usa el 5512. "
                "Los teléfonos lo encuentran solos; si no aparece, escribe 5512 en "
                "'Puerto adicional' del teléfono.")
        finally:
            server.stop()

    def test_access_denied_10013_tries_next(self, binder):
        b = binder({5510: 10013})
        server, _ = _server()
        try:
            assert server.start() and server.port == 5511
            assert b.tried == [5510, 5511]
        finally:
            server.stop()

    def test_own_instance_no_second_server(self, binder):
        b = binder({5510: 10048}, own={5510})
        server, _ = _server()
        assert server.start() is False and not server.is_running()
        assert server.other_instance is True
        assert server.start_error == "Restaurant Pro ya está abierto en esta PC"
        assert b.tried == [5510]                    # no abrió 5511

    def test_all_busy_clear_error(self, binder):
        binder({p: 10048 for p in range(5510, 5516)})
        server, _ = _server()
        assert server.start() is False
        assert "No se pudo abrir ningún puerto" in server.start_error
        assert "5510, 5511, 5512, 5513, 5514, 5515" in server.start_error

    def test_alternate_is_not_saved(self, binder):
        binder({5510: 10048})
        server, settings = _server()
        try:
            server.start()
            assert server.port == 5511 and settings["comandas.port"] == 5510
            assert server.preferred_port == 5510
        finally:
            server.stop()
        assert server.port == 5510                  # detenido: vuelve al guardado

    def test_manual_port_respected(self, binder):
        b = binder()
        server, _ = _server(**{"comandas.port": 6123})
        try:
            assert server.start() and server.port == 6123 and b.tried == [6123]
        finally:
            server.stop()

    def test_restart_retries_preferred(self, binder):
        b = binder({5510: 10048})
        server, _ = _server()
        server.start()
        server.stop()
        b.busy.clear()
        try:
            assert server.start() and server.port == 5510 and server.port_notice == ""
        finally:
            server.stop()


class TestPortsRealSockets:
    """Con sockets de verdad (127.0.0.1) y el servidor real."""

    def test_real_busy_port_and_own_instance(self, monkeypatch):
        # puertos de prueba propios (el mismo patrón 1+5 que 5510–5515)
        base = _free_block()
        monkeypatch.setattr(cs, "FALLBACK_PORTS", tuple(range(base, base + 6)))
        monkeypatch.setattr(cs, "DEFAULT_PORT", base)
        monkeypatch.setattr(cs, "bring_other_window_to_front", lambda: True)
        foreign = socket.socket()
        foreign.bind(("0.0.0.0", base))
        foreign.listen(1)                           # otro programa (no responde)
        try:
            first, _ = _server(**{"comandas.port": base})
            assert first.start() and first.port == base + 1
            assert f"usa el {base + 1}" in first.port_notice
            try:
                second, _ = _server(**{"comandas.port": base})
                assert second.start() is False
                assert second.other_instance is True
                assert second.start_error == cs.OWN_INSTANCE_MESSAGE
            finally:
                first.stop()
        finally:
            foreign.close()

    def test_restart_after_phone_connection_keeps_same_port(self):
        """La PC deja que el teléfono cierre primero: sin TIME_WAIT propio,
        reiniciar el servidor vuelve a abrir el MISMO puerto (no un alterno)."""
        base = _free_block(1)
        server, settings = _server(**{"comandas.port": base})
        assert server.start() and server.port == base
        try:
            assert cs.probe_restaurant_pro(base) is True
            assert _ask(base, {"action": "ping"})["ok"] is True
            server.stop()
            assert server.start() and server.port == base
            assert server.port_notice == ""
            assert settings["comandas.port"] == base
        finally:
            server.stop()

    def test_probe_recognises_pin_protected_copy(self):
        server, _ = _server(**{"comandas.port": _free_block(1), "comandas.token": "9876"})
        assert server.start()
        try:
            assert cs.probe_restaurant_pro(server.port, "") is True        # «PIN incorrecto.»
            assert cs.probe_restaurant_pro(server.port, "9876") is True
        finally:
            server.stop()

    def test_probe_ignores_foreign_program(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen(1)

        def answer():
            c, _ = s.accept()
            c.recv(100)
            c.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
            c.close()

        threading.Thread(target=answer, daemon=True).start()
        try:
            assert cs.probe_restaurant_pro(s.getsockname()[1]) is False
        finally:
            s.close()
        assert cs.probe_restaurant_pro(1) is False            # nadie escucha


def _free_block(n: int = 6) -> int:
    """Primer puerto de un bloque de n puertos libres consecutivos."""
    for start in range(47000, 60000, 7):
        socks = []
        try:
            for p in range(start, start + n):
                s = socket.socket()
                s.bind(("0.0.0.0", p))
                socks.append(s)
            return start
        except OSError:
            continue
        finally:
            for s in socks:
                s.close()
    raise RuntimeError("sin puertos libres")


# ----------------------------------------------------------------------
# Integración: ping EXACTO (contrato de la APK) por TCP real
# ----------------------------------------------------------------------

def _ask(port, payload):
    with socket.create_connection(("127.0.0.1", port), timeout=3) as c:
        c.sendall((json.dumps(payload) + "\n").encode())
        return json.loads(c.makefile("rb").readline())


class TestPingContract:
    def test_ping_exact_json(self):
        from app.version import APP_VERSION

        server, _ = _server(**{"comandas.port": _free_block(1)})
        assert server.start()
        try:
            reply = _ask(server.port, {"action": "ping"})
        finally:
            server.stop()
        assert set(reply) == {"ok", "app", "version", "role", "protocol", "menu_version"}
        assert reply["ok"] is True and reply["app"] == "Restaurante Pro"
        assert reply["version"] == APP_VERSION and reply["role"] == ""
        assert reply["protocol"] == 2 and isinstance(reply["menu_version"], str)

    def test_pin_without_token(self):
        server, _ = _server(**{"comandas.port": _free_block(1), "comandas.token": "1234"})
        assert server.start()
        try:
            assert _ask(server.port, {"action": "ping"}) == \
                {"ok": False, "message": "PIN incorrecto."}
            assert _ask(server.port, {"action": "ping", "token": "1234"})["ok"] is True
        finally:
            server.stop()
