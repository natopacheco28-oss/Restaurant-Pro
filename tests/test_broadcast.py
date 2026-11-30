"""Detección por broadcast UDP + lista de IP (Ethernet/WiFi) de la PC.

Problema real: con la PC conectada por CABLE la APK no la encontraba. El
router no pasaba el multicast (mDNS) entre Ethernet y WiFi, el firewall
tomaba la red Ethernet como «Pública» y solo se mostraba una IP.
"""
from __future__ import annotations

import json
import socket
import time

import pytest

from app.core.network import broadcast as bc
from app.core.network.discovery import (
    adapter_kind,
    local_ipv4_addresses,
    local_ipv4_details,
)


# ----------------------------------------------------------------------
# IP de la PC: Ethernet, WiFi, virtuales
# ----------------------------------------------------------------------

ADAPTERS = [
    ("192.168.1.40", "Realtek PCIe GbE Family Controller | {A1}"),
    ("192.168.1.77", "Intel(R) Wi-Fi 6 AX201 160MHz | {B2}"),
    ("172.24.0.1", "Hyper-V Virtual Ethernet Adapter | vEthernet (Default Switch)"),
    ("192.168.56.1", "VirtualBox Host-Only Ethernet Adapter | {C3}"),
    ("169.254.10.2", "Bluetooth Device (PAN) | {D4}"),
    ("127.0.0.1", "Loopback | lo"),
]


class TestAddresses:
    def test_ethernet_and_wifi_both_listed_and_announced(self):
        details = local_ipv4_details("192.168.1.40", ADAPTERS)
        ips = [d["ip"] for d in details]
        assert ips[:2] == ["192.168.1.40", "192.168.1.77"]
        assert details[0]["kind"] == "ethernet" and details[0]["primary"]
        assert details[1]["kind"] == "wifi"
        # virtuales al final, APIPA/loopback fuera
        assert set(ips[2:]) == {"172.24.0.1", "192.168.56.1"}
        assert all(d["virtual"] for d in details[2:])
        assert "169.254.10.2" not in ips and "127.0.0.1" not in ips
        # mDNS anuncia las dos reales (no las virtuales)
        assert local_ipv4_addresses("192.168.1.40", ADAPTERS) == \
            ["192.168.1.40", "192.168.1.77"]

    def test_adapter_shown_without_internal_name(self):
        d = local_ipv4_details("192.168.1.40", ADAPTERS)[0]
        assert d["adapter"] == "Realtek PCIe GbE Family Controller"
        assert d["kindLabel"] == "Ethernet"

    def test_primary_behind_hyperv_switch_is_not_dropped(self):
        # Ethernet real puenteada por Hyper-V («vEthernet (Externo)»)
        adapters = [("192.168.0.15", "Hyper-V Virtual Ethernet Adapter | vEthernet (Externo)"),
                    ("192.168.0.80", "Intel Wi-Fi | {X}")]
        details = local_ipv4_details("192.168.0.15", adapters)
        assert details[0]["ip"] == "192.168.0.15" and not details[0]["virtual"]
        assert details[0]["kind"] == "ethernet"
        assert local_ipv4_addresses("192.168.0.15", adapters)[0] == "192.168.0.15"

    def test_office_network_172_is_kept_when_primary(self):
        adapters = [("172.20.5.9", "Intel Ethernet I219-LM | {E}")]
        assert local_ipv4_addresses("172.20.5.9", adapters) == ["172.20.5.9"]

    def test_only_virtual_still_returned(self):
        adapters = [("192.168.56.1", "VirtualBox Host-Only | {C}")]
        assert local_ipv4_addresses("", adapters) == ["192.168.56.1"]

    @pytest.mark.parametrize("label,kind", [
        ("Intel(R) Wi-Fi 6 AX201", "wifi"),
        ("Qualcomm Atheros 802.11ac Wireless", "wifi"),
        ("wlp2s0", "wifi"),
        ("Realtek PCIe GbE Family Controller", "ethernet"),
        ("Intel(R) Ethernet Connection I219-V", "ethernet"),
        ("enp3s0", "ethernet"),
        ("vEthernet (WSL)", "virtual"),
        ("VMware Virtual Ethernet Adapter for VMnet8", "virtual"),
        ("Tailscale Tunnel", "virtual"),
        ("Algo desconocido", "otro"),
    ])
    def test_adapter_kind(self, label, kind):
        assert adapter_kind(label, "192.168.1.5") == kind

    def test_windows_mobile_hotspot_is_valid(self):
        # «Zona con cobertura inalámbrica móvil» de Windows: 192.168.137.1
        adapters = [("192.168.137.1", "Microsoft Wi-Fi Direct Virtual Adapter #2 | {H}")]
        assert local_ipv4_addresses("", adapters) == ["192.168.137.1"]


# ----------------------------------------------------------------------
# Peticiones de descubrimiento
# ----------------------------------------------------------------------

class TestRequest:
    @pytest.mark.parametrize("data", [
        b'{"action":"discover","app":"restaurant-pro"}',
        b'{"action":"discover"}',
        b'RESTAURANT_PRO_DISCOVER',
        b'  RESTAURANT_PRO_DISCOVER\n',
    ])
    def test_valid(self, data):
        assert bc.is_request(data)

    @pytest.mark.parametrize("data", [
        b"", b"hola", b'{"action":"ping"}', b'{"action":"discover","app":"otra"}',
        b"[1,2]", b"\xff\xfe", b"RESTAURANT_PRO_DISCOVER" + b" " * 600,
    ])
    def test_invalid(self, data):
        assert not bc.is_request(data)

    @pytest.mark.parametrize("ip,ok", [
        ("192.168.1.23", True), ("10.0.0.8", True), ("172.16.4.4", True),
        ("127.0.0.1", True), ("8.8.8.8", False), ("169.254.1.1", False),
        ("0.0.0.0", False), ("224.0.0.251", False), ("nada", False),
    ])
    def test_sources(self, ip, ok):
        assert bc.allowed_source(ip) is ok


def _responder(**kw):
    kw.setdefault("name", lambda: "Restaurant Pro - Caja")
    kw.setdefault("addresses", lambda: ["192.168.1.40", "192.168.1.77"])
    kw.setdefault("tcp_port", lambda: 5510)
    return bc.BroadcastResponder(None, force_enabled=True, udp_port=0,
                                 bind_host="127.0.0.1", **kw)


class TestHandle:
    def test_reply_contents_no_secrets(self):
        r = _responder()
        reply = json.loads(r.handle(b'{"action":"discover"}', ("127.0.0.1", 40000)))
        assert reply["app"] == "restaurant-pro" and reply["protocol"] == 2
        assert reply["name"] == "Restaurant Pro - Caja" and reply["port"] == 5510
        assert "192.168.1.40" in reply["ips"] and "192.168.1.77" in reply["ips"]
        assert set(reply) == {"app", "protocol", "name", "port", "ip", "ips"}

    def test_reply_ip_is_the_interface_facing_the_phone(self, monkeypatch):
        monkeypatch.setattr(bc, "local_ip_towards", lambda ip: "192.168.1.77")
        reply = json.loads(_responder().handle(b"RESTAURANT_PRO_DISCOVER",
                                               ("192.168.1.23", 40000)))
        assert reply["ip"] == "192.168.1.77"

    def test_port_follows_settings(self):
        port = {"v": 5510}
        r = _responder(tcp_port=lambda: port["v"])
        port["v"] = 6100
        assert json.loads(r.handle(b"RESTAURANT_PRO_DISCOVER", ("127.0.0.1", 1)))["port"] == 6100

    def test_ignores_public_and_garbage(self):
        r = _responder()
        assert r.handle(b"RESTAURANT_PRO_DISCOVER", ("8.8.8.8", 1)) is None
        assert r.handle(b"hola", ("192.168.1.2", 1)) is None

    def test_rate_limited_per_source(self):
        r = _responder()
        got = [r.handle(b"RESTAURANT_PRO_DISCOVER", ("192.168.1.9", 1)) for _ in range(15)]
        assert sum(x is not None for x in got) == bc.RATE_MAX
        assert r.handle(b"RESTAURANT_PRO_DISCOVER", ("192.168.1.10", 1)) is not None

    def test_disabled_by_setting(self):
        class S:
            def get(self, key, default=None):
                return False if key == "comandas.discovery" else default

        r = bc.BroadcastResponder(S(), udp_port=0, bind_host="127.0.0.1")
        assert r.start() is False and r.status()["state"] == "disabled"


# ----------------------------------------------------------------------
# Sockets reales (UDP en 127.0.0.1)
# ----------------------------------------------------------------------

def _ask(port: int, payload: bytes, timeout: float = 2.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(timeout)
    try:
        s.sendto(payload, ("127.0.0.1", port))
        data, src = s.recvfrom(4096)
        return json.loads(data), src
    finally:
        s.close()


class TestRealSocket:
    def test_round_trip(self):
        r = _responder()
        assert r.start() is True
        try:
            assert r.status()["state"] == "listening" and r.udp_port > 0
            reply, src = _ask(r.udp_port, b'{"action":"discover","app":"restaurant-pro"}')
            assert reply["name"] == "Restaurant Pro - Caja" and reply["port"] == 5510
            assert src[0] == "127.0.0.1"          # la APK usa la IP de ORIGEN
            assert r.replies == 1
        finally:
            r.stop()
        assert r.status()["state"] == "off"

    def test_garbage_gets_no_answer_and_thread_survives(self):
        r = _responder()
        r.start()
        try:
            with pytest.raises(socket.timeout):
                _ask(r.udp_port, b"\x00\x01basura", timeout=0.5)
            reply, _ = _ask(r.udp_port, b"RESTAURANT_PRO_DISCOVER")
            assert reply["app"] == "restaurant-pro"
        finally:
            r.stop()

    def test_port_in_use_reports_error_without_raising(self):
        busy = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        busy.bind(("127.0.0.1", 0))
        try:
            r = bc.BroadcastResponder(None, force_enabled=True, bind_host="127.0.0.1",
                                      udp_port=busy.getsockname()[1])
            assert r.start() is False
            assert r.status()["state"] == "error"
            assert "otra copia" in r.status()["message"]
        finally:
            busy.close()

    def test_restart(self):
        r = _responder()
        for _ in range(3):
            assert r.start() is True
            assert _ask(r.udp_port, b"RESTAURANT_PRO_DISCOVER")[0]["protocol"] == 2
            r.stop()


# ----------------------------------------------------------------------
# Integración con el servidor de comandas
# ----------------------------------------------------------------------

class _Settings:
    def __init__(self, **values):
        self.values = {"comandas.enabled": True, "comandas.port": 0, **values}

    def get(self, key, default=None):
        return self.values.get(key, default)


class _Adv:
    def __init__(self):
        self.calls = []

    def publish(self, port):
        self.calls.append(("publish", port))

    def withdraw(self, *a, **k):
        self.calls.append(("withdraw",))

    def status(self):
        return {"state": "off", "message": "", "name": "", "port": 0, "addresses": []}

    def shutdown(self, *a, **k):
        pass


def _free_tcp_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class TestServerIntegration:
    def test_broadcast_follows_server_lifecycle(self):
        from app.core.network.comanda_server import ComandaServer

        port = _free_tcp_port()
        resp = _responder(tcp_port=lambda: port)
        server = ComandaServer(None, None, None, _Settings(**{"comandas.port": port}),
                               advertiser=_Adv(), broadcast=resp)
        assert server.start()
        try:
            assert server.broadcast_status()["state"] == "listening"
            reply, _ = _ask(resp.udp_port, b"RESTAURANT_PRO_DISCOVER")
            assert reply["port"] == port
            # el TCP sigue respondiendo el ping de siempre
            with socket.create_connection(("127.0.0.1", port), timeout=3) as c:
                c.sendall(b'{"action":"ping"}\n')
                line = c.makefile("rb").readline()
            assert json.loads(line)["ok"] is True
        finally:
            server.stop()
        assert server.broadcast_status()["state"] == "off"

    def test_broadcast_failure_never_breaks_tcp(self):
        from app.core.network.comanda_server import ComandaServer

        class Broken:
            def start(self):
                raise RuntimeError("sin red")

            def stop(self):
                raise RuntimeError("sin red")

            def status(self):
                raise RuntimeError("sin red")

        port = _free_tcp_port()
        server = ComandaServer(None, None, None, _Settings(**{"comandas.port": port}),
                               advertiser=_Adv(), broadcast=Broken())
        assert server.start() is True
        try:
            assert server.is_running()
            assert server.broadcast_status()["state"] == "error"
        finally:
            server.stop()
        assert not server.is_running()

    def test_tcp_port_is_exclusive_on_windows_option(self, monkeypatch):
        """Con SO_EXCLUSIVEADDRUSE (Windows) no se usa SO_REUSEADDR."""
        from app.core.network import comanda_server as cs

        seen = []
        real_socket = socket.socket

        class Spy(real_socket):
            def setsockopt(self, level, opt, value):
                seen.append(opt)
                if opt == 0x7FFF:          # opción ficticia en Linux
                    return None
                return super().setsockopt(level, opt, value)

        monkeypatch.setattr(cs.socket, "SO_EXCLUSIVEADDRUSE", 0x7FFF, raising=False)
        monkeypatch.setattr(cs.socket, "socket", Spy)
        port = _free_tcp_port()
        server = cs.ComandaServer(None, None, None, _Settings(**{"comandas.port": port}),
                                  advertiser=_Adv(), broadcast=_responder())
        try:
            assert server.start()
            assert 0x7FFF in seen and socket.SO_REUSEADDR not in seen
        finally:
            server.stop()
