#!/usr/bin/env python3
"""Cliente de referencia del protocolo de comandas (para la APK Android).

Envía peticiones JSON al PC principal por TCP y imprime la respuesta.
Útil para probar la conexión desde cualquier equipo de la red:

    python scripts/comanda_client.py 192.168.1.10 ping
    python scripts/comanda_client.py 192.168.1.10 menu
    python scripts/comanda_client.py 192.168.1.10 comanda --mesero Juan \\
        --mesa "Mesa 5" --item "Tacos al pastor" --cant 2 --nota "sin cebolla"
    python scripts/comanda_client.py 192.168.1.10 comandas --estado pendiente
    python scripts/comanda_client.py 192.168.1.10 sync --version a1b2c3d4e5f60718
    python scripts/comanda_client.py 192.168.1.10 imagen --producto 5 --guardar taco.jpg
    # APK Restaurant Pro Móvil 1.1
    python scripts/comanda_client.py 192.168.1.10 foto --producto 5 --guardar taco.jpg
    python scripts/comanda_client.py 192.168.1.10 usuario --usuario-id 3 --rol mesero

Protocolo completo (sincronización del menú y miniaturas): docs/PROTOCOLO_APK.md
"""
from __future__ import annotations

import argparse
import base64
import json
import socket

DEFAULT_PORT = 5510


def request(host: str, port: int, payload: dict, pin: str = "") -> dict:
    if pin:
        payload["token"] = pin
    with socket.create_connection((host, port), timeout=8) as sock:
        sock.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
        buffer = b""
        while b"\n" not in buffer:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buffer += chunk
    return json.loads(buffer.decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Cliente de comandas")
    parser.add_argument("host", help="IP del PC principal")
    parser.add_argument("action",
                        choices=["ping", "login", "personal", "menu",
                                 "comanda", "comandas", "sync", "imagen",
                                 "foto", "usuario"])
    parser.add_argument("--puerto", type=int, default=DEFAULT_PORT)
    parser.add_argument("--pin", default="")
    parser.add_argument("--mesero", default="Mesero")
    parser.add_argument("--mesero-id", type=int, default=0,
                        help="ID del mesero registrado (Ajustes → Meseros)")
    parser.add_argument("--mesero-pin", default="",
                        help="PIN del mesero (si lo tiene)")
    parser.add_argument("--rol", default="mesero",
                        choices=["mesero", "cocina"],
                        help="Rol para login/personal (mesero o cocina)")
    parser.add_argument("--nombre", default="",
                        help="Nombre de usuario para login")
    parser.add_argument("--mesa", default="Mesa 1")
    parser.add_argument("--item", action="append", default=[],
                        help="Producto (repetible)")
    parser.add_argument("--cant", action="append", default=[],
                        help="Cantidad por ítem (repetible)")
    parser.add_argument("--nota", action="append", default=[])
    parser.add_argument("--nota-mesa", default="")
    parser.add_argument("--estado", default="pendiente")
    parser.add_argument("--version", default="",
                        help="menu_version que ya tiene la APK (sync)")
    parser.add_argument("--producto", type=int, default=0,
                        help="ID del producto (imagen)")
    parser.add_argument("--size", type=int, default=256,
                        help="Tamaño de la miniatura (64-512)")
    parser.add_argument("--usuario-id", type=int, default=0,
                        help="ID del usuario (user_status)")
    parser.add_argument("--guardar", default="",
                        help="Archivo donde guardar la miniatura (imagen)")
    args = parser.parse_args()

    if args.action == "ping":
        payload = {"action": "ping"}
    elif args.action == "login":
        payload = {"action": "login", "role": args.rol,
                   "user": args.nombre, "pin": args.pin}
    elif args.action == "personal":
        payload = {"action": "waiters", "role": args.rol}
    elif args.action == "menu":
        payload = {"action": "menu"}
    elif args.action == "comandas":
        payload = {"action": "comandas", "status": args.estado}
    elif args.action == "sync":
        payload = {"action": "sync", "menu_version": args.version}
    elif args.action == "imagen":
        payload = {"action": "image", "product_id": args.producto,
                   "size": args.size}
    elif args.action == "foto":
        payload = {"action": "product_image", "product_id": args.producto}
    elif args.action == "usuario":
        payload = {"action": "user_status", "user_id": args.usuario_id,
                   "role": args.rol}
    else:
        items = []
        for i, name in enumerate(args.item):
            try:
                qty = float(args.cant[i]) if i < len(args.cant) else 1
            except ValueError:
                qty = 1
            note = args.nota[i] if i < len(args.nota) else ""
            items.append({"name": name, "qty": qty, "note": note})
        if not items:
            items = [{"name": "Prueba de comanda", "qty": 1, "note": ""}]
        payload = {"action": "new_comanda", "waiter": args.mesero,
                   "waiter_id": args.mesero_id, "pin": args.mesero_pin,
                   "table": args.mesa, "note": args.nota_mesa, "items": items}

    try:
        response = request(args.host, args.puerto, payload, args.pin)
    except OSError as exc:
        print(f"NO se pudo conectar a {args.host}:{args.puerto} — {exc}")
        return 1
    if args.action in ("imagen", "foto") and response.get("ok"):
        key = "data" if args.action == "imagen" else "image_base64"
        data = base64.b64decode(response.pop(key, ""))
        if args.guardar:
            with open(args.guardar, "wb") as handle:
                handle.write(data)
            print(f"Miniatura guardada en {args.guardar} ({len(data)} bytes)")
        response[key] = f"<{len(data)} bytes JPEG en base64>"
    print(json.dumps(response, ensure_ascii=False, indent=2))
    return 0 if response.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
