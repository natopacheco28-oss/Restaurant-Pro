"""Conexión MANUAL con la APK: IP de esta PC, puertos 5510–5515 y ping.

Ya no hay detección automática (ni mDNS ni broadcast): el panel muestra la IP
y el puerto y el usuario los escribe en la APK. Las redes son SIMULADAS
(adaptadores falsos con los mismos datos que devuelve GetAdaptersAddresses
en Windows); la prueba con teléfonos reales queda pendiente.
"""
from __future__ import annotations

import json
import logging
import socket
import threading

import pytest

from app.core.network import comanda_server as cs
from app.core.network import netinfo
from app.core.network.netinfo import RawIp, choose, pc_addresses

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


VPN = RawIp("10.6.0.2", 32, "WireGuard", "WireGuard Tunnel", 53, True, True, 5)
APIPA = RawIp("169.254.77.12", 16, "Ethernet", "Realtek PCIe GbE Family Controller",
              6, True, False, 25)


def ips(items, route=""):
    return [a.ip for a in choose(items, route)]


@pytest.fixture(autouse=True)
def _reset_netinfo():
    netinfo._state.update(addresses=None, ts=0.0)
    netinfo._last_logged = None
    yield
    netinfo._state.update(addresses=None, ts=0.0)


def fake_system(monkeypatch, items, route=""):
    box = {"items": list(items), "route": route}
    monkeypatch.setattr(netinfo, "collect_raw", lambda: (list(box["items"]), "simulada"))
    monkeypatch.setattr(netinfo, "route_ipv4", lambda: box["route"])
    return box


# ----------------------------------------------------------------------
# IP de esta PC (la que se escribe en la APK)
# ----------------------------------------------------------------------

class TestPcAddress:
    def test_wifi_plus_wsl_plus_default_switch(self):
        found = choose([WSL, WIFI_35, DEFAULT_SWITCH, LOOPBACK], "192.168.1.35")
        assert found[0].ip == "192.168.1.35" and found[0].primary
        assert found[0].kind_label == "Wi-Fi" and found[0].warning == ""
        # las virtuales no se ofrecen como «otras direcciones»
        assert netinfo.other_addresses(found) == []

    def test_route_ip_is_used_even_if_adapter_list_misses_it(self):
        # el caso de la PC del restaurante: la lista no trae la tarjeta
        found = choose([WSL, LOOPBACK], "192.168.1.80")
        assert found[0].ip == "192.168.1.80" and found[0].warning == ""
        assert choose([LOOPBACK], "192.168.1.80")[0].ip == "192.168.1.80"

    def test_route_ip_wins_even_with_odd_adapter_name(self):
        odd = RawIp("192.168.1.50", 24, "Ethernet", "Realtek PCIe GbE", 53, True, True, 25)
        found = choose([odd, LOOPBACK], "192.168.1.50")
        assert found[0].ip == "192.168.1.50"

    def test_ethernet_and_wifi_route_first_other_listed(self):
        found = choose([WIFI_40, ETH_10], "10.0.0.20")
        assert [a.ip for a in found] == ["10.0.0.20", "192.168.0.40"]
        assert [a.ip for a in netinfo.other_addresses(found)] == ["192.168.0.40"]

    def test_without_route_gateway_and_metric_decide(self):
        assert ips([WIFI_40, ETH_10], "") == ["10.0.0.20", "192.168.0.40"]

    def test_real_172_network_has_no_warning(self):
        office = RawIp("172.20.4.15", 24, "Ethernet", "Intel I219-V", 6, True, True, 10)
        found = choose([office, WSL], "172.20.4.15")
        assert found[0].ip == "172.20.4.15" and found[0].warning == ""

    def test_hyperv_external_switch_with_gateway_is_the_real_network(self):
        ext = RawIp("192.168.1.44", 24, "vEthernet (Externo)", "Hyper-V Virtual Ethernet Adapter",
                    6, True, True, 15)
        found = choose([ext, WSL], "192.168.1.44")
        assert found[0].ip == "192.168.1.44" and found[0].warning == ""
        assert found[0].kind == "ethernet"

    def test_vpn_route_does_not_beat_the_real_wifi(self):
        assert ips([VPN, WIFI_35], "10.6.0.2")[0] == "192.168.1.35"

    def test_never_empty_apipa_shown_with_warning(self):
        found = choose([APIPA, LOOPBACK], "")
        assert found[0].ip == "169.254.77.12"
        assert found[0].warning == netinfo.WARN_APIPA

    def test_never_empty_only_virtual_shown_with_warning(self):
        found = choose([WSL, LOOPBACK], "")
        assert found[0].ip == "172.19.208.1" and found[0].warning == netinfo.WARN_VIRTUAL

    def test_public_address_warns(self):
        pub = RawIp("201.141.5.9", 24, "Ethernet", "Intel I219-V", 6, True, True, 10)
        assert choose([pub], "201.141.5.9")[0].warning == netinfo.WARN_PUBLIC

    def test_real_ip_beats_apipa_and_virtual(self):
        assert ips([APIPA, WSL, WIFI_35], "")[0] == "192.168.1.35"

    def test_only_loopback_means_no_address(self):
        assert choose([LOOPBACK], "") == []
        assert choose([LOOPBACK], "127.0.0.1") == []

    def test_adapter_down_ignored(self):
        down = RawIp("192.168.1.9", 24, "Ethernet", "Intel I219-V", 6, False, True, 10)
        assert ips([down, WIFI_35], "192.168.1.35") == ["192.168.1.35"]

    def test_duplicates_keep_the_detailed_entry(self):
        bare = RawIp("192.168.1.35")
        found = choose([bare, WIFI_35], "192.168.1.35")
        assert len(found) == 1 and found[0].kind == "wifi"

    def test_panel_label(self):
        d = choose([WIFI_35], "192.168.1.35")[0].to_dict()
        assert d["adapter"] == "Intel(R) Wi-Fi 6 AX201 160MHz" and d["kindLabel"] == "Wi-Fi"


class TestSystemReading:
    def test_ip_change_35_to_60(self, monkeypatch):
        box = fake_system(monkeypatch, [WIFI_35], "192.168.1.35")
        assert netinfo.primary_ip() == "192.168.1.35"
        box.update(items=[WIFI_60], route="192.168.1.60")
        netinfo._state["ts"] = 0.0                       # vence la caché de 4 s
        assert netinfo.primary_ip() == "192.168.1.60"
        assert cs.best_lan_ip() == "192.168.1.60" and cs.lan_ips() == ["192.168.1.60"]

    def test_cache_reused_within_4_seconds(self, monkeypatch):
        calls = []
        monkeypatch.setattr(netinfo, "collect_raw",
                            lambda: (calls.append(1) or [WIFI_35], "simulada"))
        monkeypatch.setattr(netinfo, "route_ipv4", lambda: "192.168.1.35")
        netinfo.current()
        netinfo.current()
        assert len(calls) == 1

    def test_hostname_addresses_added_as_backup(self, monkeypatch):
        def boom():
            raise OSError("sin API")

        monkeypatch.setattr(netinfo, "_linux_raw", boom)
        monkeypatch.setattr(netinfo, "_windows_raw", boom)
        monkeypatch.setattr(netinfo, "_ifaddr_raw", boom)
        monkeypatch.setattr(netinfo, "_hostname_raw", lambda: [RawIp("192.168.1.90")])
        raw, source = netinfo.collect_raw()
        assert [r.ip for r in raw] == ["192.168.1.90"] and "nombre del equipo" in source

    def test_route_uses_udp_connect_without_sending(self):
        ip = netinfo.route_ipv4()
        assert ip == "" or netinfo.usable(ip)

    def test_log_shows_choice(self, monkeypatch, caplog):
        fake_system(monkeypatch, [WSL, WIFI_35], "192.168.1.35")
        with caplog.at_level(logging.INFO):
            pc_addresses()
        assert "IP de esta PC 192.168.1.35" in caplog.text

    def test_no_discovery_modules_left(self):
        import importlib.util

        assert importlib.util.find_spec("app.core.network.discovery") is None
        assert importlib.util.find_spec("app.core.network.broadcast") is None


class TestServerHasNoDiscovery:
    def test_server_has_no_advertiser_or_broadcast(self):
        server, _ = _server()
        assert not hasattr(server, "advertiser") and not hasattr(server, "broadcast")


# ----------------------------------------------------------------------
# Puertos 5510 → 5511 … 5515
# ----------------------------------------------------------------------

class _Settings(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def set(self, k, v, save=True):
        self[k] = v


def _server(settings=None, **values):
    settings = settings or _Settings({"comandas.enabled": True, "comandas.port": 5510,
                                      **values})
    return cs.ComandaServer(None, None, None, settings), settings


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
        finally:
            server.stop()

    def test_two_busy_goes_to_5512_with_exact_warning(self, binder):
        binder({5510: 10048, 5511: 98})
        server, settings = _server()
        try:
            assert server.start() and server.port == 5512
            assert server.port_notice == (
                "El puerto 5510 está ocupado por otro programa. Restaurant Pro usa el "
                "5512: en la APK escribe 5512 como puerto.")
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
