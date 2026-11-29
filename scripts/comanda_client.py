#!/usr/bin/env python3
"""Cliente de referencia del protocolo de comandas (para la APK Android).

Envía peticiones JSON al PC principal por TCP y imprime la respuesta.
Útil para probar la conexión desde cualquier equipo de la red:

    python scripts/comanda_client.py 192.168.1.10 ping
    python scripts/comanda_client.py 192.168.1.10 menu
    python scripts/comanda_client.py 192.168.1.10 comanda --mesero Juan \\
        --mesa "Mesa 5" --item "Tacos al pastor" --cant 2 --nota "sin cebolla"
    python scripts/comanda_client.py 192.168.1.10 comandas --estado pendiente
"""
from __future__ import annotations

import argparse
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
            chunk = sock.recv(4096)
            if not chunk:
                break
            buffer += chunk
    return json.loads(buffer.decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Cliente de comandas")
    parser.add_argument("host", help="IP del PC principal")
    parser.add_argument("action",
                        choices=["ping", "login", "personal", "menu",
                                 "comanda", "comandas"])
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
    print(json.dumps(response, ensure_ascii=False, indent=2))
    return 0 if response.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
