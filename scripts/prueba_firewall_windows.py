"""Prueba REAL del firewall de Windows (CI, runner con administrador).

1. Crea una regla de BLOQUEO para el programa (como la que deja Windows si
   se pulsa «Cancelar» en su aviso).
2. Consulta el estado → debe faltar todo y reportar el bloqueo.
3. Intenta el camino real con aviso UAC (ShellExecuteEx «runas»); en CI no
   hay escritorio interactivo, así que solo se informa el resultado.
4. Aplica el MISMO script directamente (el runner ya es administrador).
5. Consulta → TCP, UDP 5353 y UDP 5510 permitidos en CUALQUIER perfil
   (Ethernet suele quedar «Pública»), solo desde la red local; bloqueo
   desactivado. Antes se crean reglas antiguas (solo Privado/Dominio) para
   comprobar que se detectan y se reemplazan.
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

BLOCK_NAME = "Restaurant Pro - PRUEBA bloqueo"
CI = bool(os.environ.get("GITHUB_ACTIONS"))


def note(text: str, level: str = "notice") -> None:
    """Anotación visible en GitHub Actions (consultable por la API)."""
    print(text)
    if CI:
        clean = str(text).replace("\n", " ").replace("%", "%25")
        print(f"::{level} title=Firewall::{clean}")
PORT = 5517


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


def cleanup(exe: str) -> None:
    ps(f"Get-NetFirewallRule -Group '{fw.RULE_GROUP}' -ErrorAction SilentlyContinue"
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

    cleanup(exe)
    try:
        made = ps(f"New-NetFirewallRule -DisplayName '{BLOCK_NAME}' -Direction Inbound "
                  f"-Action Block -Program '{exe}' -Profile Any | Out-Null")
        check("regla de bloqueo de prueba creada", made.returncode == 0, made.stderr[:200])
        # reglas de la versión anterior: solo Privado/Dominio (no sirven si
        # Windows marcó la red Ethernet como Pública)
        old = ps(f"New-NetFirewallRule -DisplayName '{fw.tcp_rule_name(PORT)}' "
                 f"-Group '{fw.RULE_GROUP}' -Direction Inbound -Action Allow -Protocol TCP "
                 f"-LocalPort {PORT} -Program '{exe}' -Profile Private,Domain | Out-Null")
        check("regla antigua (solo privada) creada", old.returncode == 0, old.stderr[:200])

        st = fw.check_status(PORT)
        note("estado inicial:" + str(st.get("message")))
        check("consulta funciona sin errores", st.get("checked") is True)
        check("detecta reglas faltantes o antiguas",
              st.get("tcp") is False and st.get("mdns") is False
              and st.get("broadcast") is False)
        check("detecta el bloqueo", int(st.get("blocks") or 0) >= 1, st.get("blocks"))

        uac = fw.apply_rules(PORT, elevate=lambda p, t: fw._shell_execute_elevated(p, 45))
        note("camino UAC (informativo en CI):" + str(uac.get("message")))

        res = fw.apply_rules(PORT, elevate=direct_elevate)
        note("aplicar:" + str(res.get("message")))
        check("aplicar reglas", res.get("ok") is True)

        st = fw.check_status(PORT)
        note("estado final:" + str(st.get("message")))
        check("TCP permitido", st.get("tcp") is True)
        check("UDP 5353 permitido", st.get("mdns") is True)
        check("UDP 5510 (broadcast) permitido", st.get("broadcast") is True)
        check("estado final OK", st.get("ok") is True, st.get("message"))
        check("bloqueo desactivado", int(st.get("blocks") or 0) == 0, st.get("blocks"))

        for name in (fw.tcp_rule_name(PORT), fw.RULE_MDNS, fw.RULE_BROADCAST):
            prof = ps(f"(Get-NetFirewallRule -DisplayName '{name}').Profile")
            remote = ps(f"((Get-NetFirewallRule -DisplayName '{name}' | "
                        "Get-NetFirewallAddressFilter).RemoteAddress) -join ','")
            note(f"{name}: perfil={prof.stdout.strip()} remoto={remote.stdout.strip()}")
            check(f"{name}: cualquier perfil", prof.stdout.strip() == "Any", prof.stdout.strip())
            r = remote.stdout.strip()
            check(f"{name}: solo red local",
                  "LocalSubnet" in r and "192.168.0.0" in r and r.lower() != "any", r)

        again = fw.apply_rules(PORT, elevate=direct_elevate)
        count = ps(f"@(Get-NetFirewallRule -Group '{fw.RULE_GROUP}').Count")
        check("reaplicar no duplica reglas", again.get("ok") and count.stdout.strip() == "3",
              count.stdout.strip())
    finally:
        cleanup(exe)
        left = ps(f"@(Get-NetFirewallRule -Group '{fw.RULE_GROUP}' "
                  "-ErrorAction SilentlyContinue).Count")
        print("   reglas restantes tras limpiar:", left.stdout.strip())

    note("RESULTADO: " + ("TODO OK" if not failures else f"FALLOS: {failures}"),
         "notice" if not failures else "error")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
