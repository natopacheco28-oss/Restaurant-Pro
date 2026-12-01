"""Prueba REAL de la red en Windows (CI): IP de la PC y puertos 5510–5515.

1. Lee los adaptadores con GetAdaptersAddresses (ctypes, sin PowerShell) y
   la ruta del sistema, y muestra la IP que el panel pide escribir en la APK.
2. Comprueba que hay una IP, que la principal es la de la ruta (no la de
   vEthernet/WSL ni APIPA) y que la lectura tarda poco.
3. Puertos con sockets REALES (SO_EXCLUSIVEADDRUSE):
   - 5510 ocupado por otro programa → el servidor usa 5511 y avisa;
   - una segunda copia de Restaurant Pro → no abre otro servidor;
   - 5510–5515 ocupados → error claro;
   - el puerto alterno no se guarda.

Uso:  python scripts/prueba_red_windows.py      (código 0 = correcto)
"""
from __future__ import annotations

import os
import socket
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.network import comanda_server as cs  # noqa: E402
from app.core.network import netinfo  # noqa: E402

CI = bool(os.environ.get("GITHUB_ACTIONS"))
# la consola de Windows es cp1252: sin esto, «→» tumba el script
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
failures: list[str] = []


def note(text: str, level: str = "notice") -> None:
    print(text)
    if CI:
        clean = str(text).replace("\n", " ").replace("%", "%25")
        print(f"::{level} title=Red Windows::{clean}")


def check(name: str, cond: bool, extra: str = "") -> None:
    line = ("OK   " if cond else "FAIL ") + name + (f"  [{extra}]" if extra else "")
    if cond:
        print(line)
    else:
        note(line, "error")
        failures.append(name)


class Settings(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def set(self, k, v, save=True):
        self[k] = v


def server(port: int = 5510):
    s = Settings({"comandas.enabled": True, "comandas.port": port})
    return cs.ComandaServer(None, None, None, s), s


def occupy(port: int) -> socket.socket:
    sock = socket.socket()
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", port))
    sock.listen(1)
    return sock


def main() -> int:
    # ---------------- 1-2: IP de esta PC ----------------
    t0 = time.perf_counter()
    raw, source = netinfo.collect_raw()
    route = netinfo.route_ipv4()
    elapsed = time.perf_counter() - t0
    found = netinfo.choose(raw, route)
    note(f"fuente={source} ({elapsed * 1000:.0f} ms), {len(raw)} IPv4, ruta={route}")
    for r in raw:
        print(f"leido: {r.alias!r} | {r.description!r} | {r.ip}/{r.prefix} tipo={r.if_type} "
              f"activo={r.up} puerta={r.has_gateway} metrica={r.metric}")
    for a in found:
        note(f"IP: {a.ip} {a.kind_label} ({a.adapter_alias}) puerta="
             f"{a.has_default_gateway} metrica={a.route_metric}"
             + (" PRINCIPAL" if a.primary else "") + (" [ruta]" if a.in_route else "")
             + (f" AVISO: {a.warning}" if a.warning else ""))
    if sys.platform.startswith("win"):
        check("lee con GetAdaptersAddresses (ctypes)", source.startswith("GetAdaptersAddresses"),
              source)
        check("el loopback se lee y no se ofrece",
              any(r.ip.startswith("127.") for r in raw)
              and not any(a.ip.startswith("127.") for a in found))
    check("lectura rápida (< 2 s)", elapsed < 2.0, f"{elapsed:.2f}s")
    check("hay una IP para mostrar en el panel", bool(found))
    if found:
        main_ip = found[0]
        check("la principal es la de la ruta del sistema",
              not route or main_ip.in_route, f"{main_ip.ip} / ruta {route}")
        check("la principal no es virtual ni APIPA", not main_ip.warning, main_ip.warning)
        flags = [bool(a.warning) for a in found]
        check("las virtuales (vEthernet nat, WSL…) van detrás", flags == sorted(flags),
              ", ".join(a.ip for a in found))
        check("primary_ip() coincide", netinfo.primary_ip() == main_ip.ip)

    # ---------------- 3: puertos ----------------
    blockers = []
    try:
        blockers.append(occupy(5510))
        try:
            occupy(5510)
            check("5510 queda en uso exclusivo", False)
        except OSError as exc:
            code = getattr(exc, "winerror", None) or exc.errno
            print(f"bind sobre 5510 ocupado: {cs.describe_bind_error(exc)}")
            check("bind ocupado = error 10048/98", code in (10048, 98), str(code))

        first, settings = server()
        check("5510 ocupado → usa 5511", first.start() and first.port == 5511, str(first.port))
        print("aviso: " + first.port_notice)
        check("aviso con el texto exacto", first.port_notice == cs.port_notice(5510, 5511))
        check("el alterno no se guarda", settings["comandas.port"] == 5510)
        try:
            second, _ = server()
            ok = second.start()
            check("segunda copia: no abre otro servidor",
                  ok is False and second.other_instance is True, second.start_error)
            note("segunda copia: " + second.start_error)
        finally:
            first.stop()

        for p in range(5511, 5516):
            blockers.append(occupy(p))
        third, _ = server()
        check("5510–5515 ocupados → error claro",
              third.start() is False and "No se pudo abrir ningún puerto" in third.start_error,
              third.start_error)
    finally:
        for b in blockers:
            b.close()
    fourth, _ = server()
    try:
        check("libres de nuevo → 5510", fourth.start() and fourth.port == 5510)
        # una conexión (como la de un teléfono) y reinicio inmediato: debe
        # volver a abrir el MISMO puerto (la PC no queda en TIME_WAIT)
        cs.probe_restaurant_pro(5510)
        fourth.stop()
        check("reinicio tras una conexión → otra vez 5510",
              fourth.start() and fourth.port == 5510, str(fourth.port))
    finally:
        fourth.stop()

    note("RESULTADO: " + ("TODO OK" if not failures else f"FALLOS: {failures}"),
         "notice" if not failures else "error")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
