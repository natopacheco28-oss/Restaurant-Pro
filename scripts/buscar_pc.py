"""Busca en la red las PCs con Restaurant Pro (lo mismo que hace la APK).

Uso (desde otra PC/laptop de la MISMA red, con `pip install zeroconf`):

    python scripts/buscar_pc.py            # escucha 8 segundos
    python scripts/buscar_pc.py 20         # escucha 20 segundos
    python scripts/buscar_pc.py 8 --ping   # además prueba {"action":"ping"}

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


def main() -> int:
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
