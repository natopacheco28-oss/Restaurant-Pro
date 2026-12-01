"""Prueba REAL del instalador en Windows (CI, runner con administrador).

1. Instala en silencio SIN la casilla del firewall → no crea reglas.
2. Instala en silencio CON la casilla (marcada por defecto) → crea
   «Restaurant Pro» (el .exe instalado) y «Restaurant Pro TCP» 5510-5515,
   y el programa las da por buenas (check_status → ok). Las reglas UDP de la
   detección automática de versiones anteriores se borran siempre.
3. Reinstalar no duplica reglas.
4. Desinstala → las reglas desaparecen.

Uso:  python scripts/prueba_instalador_windows.py dist\\installer\\RestaurantePro-Setup.exe
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.network import firewall as fw  # noqa: E402

CI = bool(os.environ.get("GITHUB_ACTIONS"))
# la consola de Windows es cp1252: sin esto, «→» tumba el script
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
DIR = Path(r"C:\RPInstallTest")
NAMES = [fw.RULE_PROGRAM, fw.RULE_TCP]
OBSOLETE = [fw.RULE_MDNS, fw.RULE_BROADCAST]
failures: list[str] = []


def note(text: str, level: str = "notice") -> None:
    print(text)
    if CI:
        clean = str(text).replace("\n", " ").replace("%", "%25")
        print(f"::{level} title=Instalador::{clean}")


def check(name: str, cond: bool, extra: str = "") -> None:
    line = ("OK   " if cond else "FAIL ") + name + (f"  [{extra}]" if extra else "")
    if cond:
        print(line)
    else:
        note(line, "error")
        failures.append(name)


def ps(script: str) -> str:
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                           script], capture_output=True, text=True, timeout=120).stdout.strip()


def rule_count(names_list=None) -> int:
    names = ", ".join(f"'{n}'" for n in (names_list or NAMES))
    out = ps(f"@(Get-NetFirewallRule -DisplayName @({names}) "
             "-ErrorAction SilentlyContinue).Count")
    return int(out or 0)


def install(setup: str, tasks: str) -> int:
    log = Path(os.environ.get("RUNNER_TEMP", ".")) / "instalador.log"
    proc = subprocess.run([setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                           f"/DIR={DIR}", tasks, f"/LOG={log}"], timeout=600)
    return proc.returncode


def uninstall() -> None:
    unins = DIR / "unins000.exe"
    if not unins.exists():
        return
    subprocess.run([str(unins), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                   timeout=300)
    # el desinstalador se copia a TEMP y sigue solo: esperar a que termine
    for _ in range(120):
        if not (DIR / "RestaurantePro.exe").exists():
            break
        time.sleep(1)
    time.sleep(3)


def main() -> int:
    if not fw.is_windows():
        print("Solo Windows.")
        return 0
    setup = str(Path(sys.argv[1]).resolve())
    for args in fw.netsh_delete_args():
        subprocess.run(["netsh"] + args, capture_output=True)
    try:
        # reglas UDP que dejaba la versión con detección automática
        for name, udp in ((fw.RULE_MDNS, 5353), (fw.RULE_BROADCAST, 5510)):
            subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name={name}",
                            "dir=in", "action=allow", "protocol=UDP", f"localport={udp}"],
                           capture_output=True)
        check("reglas UDP antiguas creadas", rule_count(OBSOLETE) == 2, str(rule_count(OBSOLETE)))
        code = install(setup, "/MERGETASKS=!firewall")
        check("instalación sin la casilla", code == 0, str(code))
        check("programa instalado", (DIR / "RestaurantePro.exe").exists())
        check("sin la casilla no crea reglas", rule_count() == 0, str(rule_count()))
        check("la instalación borra las reglas UDP antiguas", rule_count(OBSOLETE) == 0,
              str(rule_count(OBSOLETE)))
        uninstall()

        code = install(setup, "/MERGETASKS=firewall")
        check("instalación con la casilla", code == 0, str(code))
        check("crea las 2 reglas", rule_count() == 2, str(rule_count()))
        check("no crea reglas UDP", rule_count(OBSOLETE) == 0, str(rule_count(OBSOLETE)))
        exe = str(DIR / "RestaurantePro.exe")
        program = ps(f"(Get-NetFirewallRule -DisplayName '{fw.RULE_PROGRAM}' | "
                     "Get-NetFirewallApplicationFilter).Program")
        check("regla del programa apunta al .exe instalado",
              program.lower() == exe.lower(), program)
        for name in NAMES:
            prof = ps(f"(Get-NetFirewallRule -DisplayName '{name}').Profile")
            port = ps(f"((Get-NetFirewallRule -DisplayName '{name}' | "
                      "Get-NetFirewallPortFilter).LocalPort) -join ','")
            print(f"{name}: perfil={prof} puerto={port}")
        fw.program_path = lambda: exe
        st = fw.check_status(5510)
        note("estado según el programa: " + str(st.get("message")))
        check("el programa da el firewall por bueno", st.get("ok") is True, st.get("message"))
        check("puerto alterno 5512 cubierto", fw.check_status(5512).get("tcp") is True)

        code = install(setup, "/MERGETASKS=firewall")
        check("reinstalar no duplica", code == 0 and rule_count() == 2, str(rule_count()))

        uninstall()
        check("desinstalar borra las reglas", rule_count() == 0, str(rule_count()))
    finally:
        uninstall()
        for args in fw.netsh_delete_args():
            subprocess.run(["netsh"] + args, capture_output=True)
        shutil.rmtree(DIR, ignore_errors=True)
    note("RESULTADO: " + ("TODO OK" if not failures else f"FALLOS: {failures}"),
         "notice" if not failures else "error")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
