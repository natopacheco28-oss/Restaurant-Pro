"""Busca en la red las PCs con Restaurant Pro (lo mismo que hace la APK).

Uso (desde otra PC/laptop de la MISMA red, con `pip install zeroconf`):

    python scripts/buscar_pc.py            # escucha 8 segundos
    python scripts/buscar_pc.py 20         # escucha 20 segundos
    python scripts/buscar_pc.py 8 --ping   # además prueba {"action":"ping"}
    python scripts/buscar_pc.py --broadcast --ping
                                           # búsqueda por broadcast UDP 5510
                                           # (no necesita zeroconf; funciona
                                           # aunque el router bloquee mDNS
                                           # entre cable y WiFi)

Muestra nombre, IP, puerto y TXT de cada PC encontrada. Recuerda: el anuncio
NO prueba la identidad de la PC; solo dice dónde hay un servidor compatible.
"""
from __future__ import annotations

import json
import socket
import sys
import time

SERVICE_TYPE = "_restaurantpro._tcp.local."


def _ping(ip: str, port: int) -> str:
    try:
        with socket.create_connection((ip, port), timeout=4) as sock:
            sock.sendall(b'{"action": "ping"}\n')
            data = b""
            while b"\n" not in data:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
        reply = json.loads(data.decode("utf-8") or "{}")
        return "responde OK" if reply.get("ok") else f"responde: {reply.get('message')}"
    except Exception as exc:  # noqa: BLE001
        return f"sin respuesta TCP ({exc})"


def _broadcast_targets() -> list[str]:
    """255.255.255.255 + el broadcast de CADA red local (p. ej. 192.168.1.255).

    Sin ruta por defecto en esa red (o con los datos móviles como ruta
    principal en un teléfono), 255.255.255.255 no sale por el WiFi; el
    broadcast de la subred sí.
    """
    import ipaddress

    targets = ["255.255.255.255"]
    try:
        import ifaddr

        for adapter in ifaddr.get_adapters():
            for ip in adapter.ips:
                if not isinstance(ip.ip, str) or ip.ip.startswith(("127.", "169.254.")):
                    continue
                net = ipaddress.IPv4Network(f"{ip.ip}/{ip.network_prefix}", strict=False)
                if net.prefixlen < 31 and str(net.broadcast_address) not in targets:
                    targets.append(str(net.broadcast_address))
    except Exception:  # noqa: BLE001 — sin ifaddr solo el broadcast general
        pass
    return targets


def broadcast_search(seconds: float, do_ping: bool) -> int:
    """Lo mismo que hará la APK: broadcast a UDP 5510 y esperar respuestas."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.5)
    request = b'{"action":"discover","app":"restaurant-pro"}'
    print(f"Buscando por broadcast (UDP 5510) durante {seconds:.0f} s en "
          f"{', '.join(_broadcast_targets())}…")
    found: dict[tuple, dict] = {}
    end = time.time() + seconds
    next_send = 0.0
    while time.time() < end:
        if time.time() >= next_send:
            for target in _broadcast_targets():
                try:
                    sock.sendto(request, (target, 5510))
                except OSError:
                    pass
            next_send = time.time() + 1.5
        try:
            data, src = sock.recvfrom(4096)
        except socket.timeout:
            continue
        try:
            reply = json.loads(data.decode("utf-8"))
        except ValueError:
            continue
        if reply.get("app") != "restaurant-pro":
            continue
        key = (src[0], int(reply.get("port") or 0))
        if key not in found:
            found[key] = reply
            print(f"+ {reply.get('name')}  →  IP {src[0]}  puerto {key[1]}")
            print(f"    todas las IP de esa PC: {', '.join(reply.get('ips') or [])}")
            if do_ping:
                print(f"    ping {src[0]}:{key[1]}: {_ping(src[0], key[1])}")
    sock.close()
    if not found:
        print("No respondió ninguna PC. Revisa: misma red, «Configurar firewall…» en la"
              " PC (UDP 5510), aislamiento de clientes del router y servidor ACTIVO.")
    return 0 if found else 1


def main() -> int:
    if "--broadcast" in sys.argv:
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        return broadcast_search(float(args[0]) if args else 5.0, "--ping" in sys.argv)
    try:
        from zeroconf import IPVersion, ServiceBrowser, Zeroconf
    except ImportError:
        print("Falta zeroconf: pip install zeroconf")
        return 2
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seconds = float(args[0]) if args else 8.0
    do_ping = "--ping" in sys.argv

    zc = Zeroconf(ip_version=IPVersion.V4Only)
    seen: dict[str, str] = {}

    class Listener:
        def add_service(self, zc_, type_, name):
            seen[name] = "add"

        def update_service(self, zc_, type_, name):
            seen[name] = "update"

        def remove_service(self, zc_, type_, name):
            seen[name] = "removed"
            print(f"- retirada: {name}")

    browser = ServiceBrowser(zc, SERVICE_TYPE, Listener())
    print(f"Buscando {SERVICE_TYPE} durante {seconds:.0f} s…")
    time.sleep(seconds)
    found = 0
    for name, state in sorted(seen.items()):
        if state == "removed":
            continue
        info = zc.get_service_info(SERVICE_TYPE, name, 3000)
        if info is None:
            print(f"? {name}: no se pudo resolver")
            continue
        found += 1
        txt = {k.decode(): (v or b"").decode() for k, v in info.properties.items()}
        compatible = txt.get("app") == "restaurant-pro" and txt.get("protocol") == "2"
        ips = info.parsed_addresses(IPVersion.V4Only)
        print(f"+ {name.replace('.' + SERVICE_TYPE, '')}")
        print(f"    IP: {', '.join(ips)}  puerto: {info.port}  host: {info.server}")
        print(f"    TXT: {txt}  → {'compatible' if compatible else 'NO compatible'}")
        if do_ping:
            for ip in ips:
                print(f"    ping {ip}:{info.port}: {_ping(ip, info.port)}")
    if not found:
        print("No se encontró ninguna PC. Revisa: misma red/WiFi, firewall (UDP 5353),"
              " aislamiento de clientes del router y que el servidor esté ACTIVO.")
    browser.cancel()
    zc.close()
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())
