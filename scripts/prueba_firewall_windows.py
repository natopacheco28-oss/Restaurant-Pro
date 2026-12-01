"""Prueba REAL del firewall de Windows (CI, runner con administrador).

1. Crea una regla de BLOQUEO para el programa (como la que deja Windows si
   se pulsa «Cancelar» en su aviso) y reglas de la versión ANTERIOR (grupo
   «Restaurant Pro», «Restaurant Pro - comandas (TCP n)»).
2. Consulta el estado → debe faltar todo y reportar el bloqueo.
3. Intenta el camino real con aviso UAC (ShellExecuteEx «runas»); en CI no
   hay escritorio interactivo, así que solo se informa el resultado.
4. Aplica el MISMO script directamente (el runner ya es administrador): usa
   netsh con las reglas «Restaurant Pro» y «Restaurant Pro TCP» (5510-5515)
   y, para un puerto manual fuera del rango, «Restaurant Pro TCP <n>». Las
   reglas UDP de la detección automática (ya eliminada) se BORRAN.
5. Consulta → todo permitido en perfiles Privado+Público, solo desde la red
   local; bloqueo desactivado; reglas antiguas borradas; reaplicar no
   duplica.
6. Limpia todo lo que creó.

Uso:  python scripts/prueba_firewall_windows.py [ruta\\RestaurantePro.exe]
Código de salida 0 = correcto.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.network import firewall as fw  # noqa: E402

BLOCK_NAME = "PRUEBA bloqueo Restaurant Pro"
OLD_NAME = "Restaurant Pro - comandas (TCP 5517)"
CI = bool(os.environ.get("GITHUB_ACTIONS"))
PORT = 5517           # puerto manual FUERA de 5510-5515 → regla extra


def note(text: str, level: str = "notice") -> None:
    """Anotación visible en GitHub Actions (consultable por la API)."""
    print(text)
    if CI:
        clean = str(text).replace("\n", " ").replace("%", "%25")
        print(f"::{level} title=Firewall::{clean}")


def ps(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                           "-ExecutionPolicy", "Bypass", "-Command", script],
                          capture_output=True, text=True, timeout=120)


def direct_elevate(script_path: str, timeout: int) -> int:
    proc = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive",
                           "-ExecutionPolicy", "Bypass", "-File", script_path],
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode:
        print("   stderr:", proc.stderr.strip()[:500])
    return proc.returncode


NAMES = [fw.RULE_PROGRAM, fw.RULE_TCP, fw.tcp_rule_name(PORT)]
OBSOLETE = [fw.RULE_MDNS, fw.RULE_BROADCAST]


def count_obsolete() -> str:
    names = ", ".join(f"'{n}'" for n in OBSOLETE)
    return ps(f"@(Get-NetFirewallRule -DisplayName @({names}) "
              "-ErrorAction SilentlyContinue).Count").stdout.strip()


def count_named() -> str:
    names = ", ".join(f"'{n}'" for n in NAMES)
    return ps(f"@(Get-NetFirewallRule -DisplayName @({names}) "
              "-ErrorAction SilentlyContinue).Count").stdout.strip()


def cleanup() -> None:
    for args in fw.netsh_delete_args(PORT):
        subprocess.run(["netsh"] + args, capture_output=True, text=True)
    ps(f"Get-NetFirewallRule -Group '{fw.LEGACY_GROUP}' -ErrorAction SilentlyContinue"
       " | Remove-NetFirewallRule")
    ps(f"Get-NetFirewallRule -DisplayName '{BLOCK_NAME}' -ErrorAction SilentlyContinue"
       " | Remove-NetFirewallRule")


def main() -> int:
    if not fw.is_windows():
        print("Solo Windows.")
        return 0
    exe = str(Path(sys.argv[1]).resolve()) if len(sys.argv) > 1 else fw.program_path()
    fw.program_path = lambda: exe          # la app usaría sys.executable (= su .exe)
    print("Programa:", exe)
    failures = []

    def check(name, cond, extra=""):
        line = ("OK   " if cond else "FAIL ") + name + (f"  [{extra}]" if extra else "")
        if cond:
            print(line)
        else:
            note(line, "error")
            failures.append(name)

    cleanup()
    try:
        made = ps(f"New-NetFirewallRule -DisplayName '{BLOCK_NAME}' -Direction Inbound "
                  f"-Action Block -Program '{exe}' -Profile Any | Out-Null")
        check("regla de bloqueo de prueba creada", made.returncode == 0, made.stderr[:200])
        old = ps(f"New-NetFirewallRule -DisplayName '{OLD_NAME}' "
                 f"-Group '{fw.LEGACY_GROUP}' -Direction Inbound -Action Allow -Protocol TCP "
                 f"-LocalPort {PORT} -Program '{exe}' -Profile Any | Out-Null")
        check("regla de la versión anterior creada", old.returncode == 0, old.stderr[:200])
        for name, udp in ((fw.RULE_MDNS, 5353), (fw.RULE_BROADCAST, 5510)):
            subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name={name}",
                            "dir=in", "action=allow", "protocol=UDP", f"localport={udp}"],
                           capture_output=True, text=True)
        check("reglas UDP antiguas (mDNS/broadcast) creadas", count_obsolete() == "2",
              count_obsolete())

        st = fw.check_status(PORT)
        note("estado inicial:" + str(st.get("message")))
        check("consulta funciona sin errores", st.get("checked") is True)
        check("detecta reglas faltantes",
              st.get("tcp") is False and st.get("program") is False)
        check("detecta el bloqueo", int(st.get("blocks") or 0) >= 1, st.get("blocks"))

        uac = fw.apply_rules(PORT, elevate=lambda p, t: fw._shell_execute_elevated(p, 45))
        note("camino UAC (informativo en CI):" + str(uac.get("message")))

        res = fw.apply_rules(PORT, elevate=direct_elevate)
        note("aplicar:" + str(res.get("message")))
        check("aplicar reglas", res.get("ok") is True)

        st = fw.check_status(PORT)
        note("estado final:" + str(st.get("message")))
        check("reglas UDP antiguas borradas", count_obsolete() == "0", count_obsolete())
        for key in ("program", "tcp"):
            check(f"{key} permitido", st.get(key) is True)
        check("estado final OK", st.get("ok") is True, st.get("message"))
        check("bloqueo desactivado", int(st.get("blocks") or 0) == 0, st.get("blocks"))
        left_old = ps(f"@(Get-NetFirewallRule -Group '{fw.LEGACY_GROUP}' "
                      "-ErrorAction SilentlyContinue).Count").stdout.strip()
        check("reglas de la versión anterior borradas", left_old == "0", left_old)
        # los puertos alternos 5511–5515 quedan cubiertos por la regla del rango
        st2 = fw.check_status(5513)
        check("puerto alterno 5513 cubierto", st2.get("tcp") is True, st2.get("message"))

        for name in NAMES:
            prof = ps(f"(Get-NetFirewallRule -DisplayName '{name}').Profile").stdout.strip()
            remote = ps(f"((Get-NetFirewallRule -DisplayName '{name}' | "
                        "Get-NetFirewallAddressFilter).RemoteAddress) -join ','").stdout.strip()
            port = ps(f"((Get-NetFirewallRule -DisplayName '{name}' | "
                      "Get-NetFirewallPortFilter).LocalPort) -join ','").stdout.strip()
            note(f"{name}: perfil={prof} puerto={port} remoto={remote}")
            check(f"{name}: perfiles Privado y Público",
                  "Private" in prof and "Public" in prof, prof)
            check(f"{name}: solo red local",
                  "LocalSubnet" in remote and "192.168.0.0" in remote
                  and remote.lower() != "any", remote)
        tcp_port = ps(f"((Get-NetFirewallRule -DisplayName '{fw.RULE_TCP}' | "
                      "Get-NetFirewallPortFilter).LocalPort) -join ','").stdout.strip()
        check("Restaurant Pro TCP = 5510-5515", tcp_port == "5510-5515", tcp_port)

        again = fw.apply_rules(PORT, elevate=direct_elevate)
        check("reaplicar no duplica reglas", again.get("ok") and count_named() == "3",
              count_named())
    finally:
        cleanup()
        print("   reglas restantes tras limpiar:", count_named())

    note("RESULTADO: " + ("TODO OK" if not failures else f"FALLOS: {failures}"),
         "notice" if not failures else "error")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
