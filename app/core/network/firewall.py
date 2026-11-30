"""Reglas del Firewall de Windows para la APK (comandas TCP + detección mDNS).

NUNCA se aplican en silencio: el programa pregunta al usuario y, si acepta,
Windows muestra su propio aviso de administrador (UAC). Solo entonces se
ejecuta el script que crea las reglas.

Reglas que se crean (entrantes, solo para ESTE programa y solo desde la RED
LOCAL: «LocalSubnet» + rangos privados 10/8, 172.16/12, 192.168/16; en
cualquier perfil, porque Windows suele marcar una conexión Ethernet nueva
como «Pública» y con reglas solo Privadas la APK seguía bloqueada):
    * «Restaurant Pro - comandas (TCP <puerto>)»       TCP <puerto configurado>
    * «Restaurant Pro - deteccion mDNS (UDP 5353)»     UDP 5353
    * «Restaurant Pro - deteccion broadcast (UDP 5510)» UDP 5510
Además, si Windows guardó reglas de BLOQUEO entrantes para este mismo
programa (por haber pulsado «Cancelar» en el aviso del firewall la primera
vez), se DESACTIVAN (no se borran) porque un bloqueo gana a cualquier
permiso. Opcionalmente marca como «Privada» la red de la IP del servidor si
estaba como «Pública».

El estado se consulta sin permisos de administrador (PowerShell
Get-NetFirewallRule), con salida JSON (independiente del idioma de Windows).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

RULE_GROUP = "Restaurant Pro"
RULE_TCP_PREFIX = "Restaurant Pro - comandas"
RULE_MDNS = "Restaurant Pro - deteccion mDNS (UDP 5353)"
MDNS_PORT = 5353
BROADCAST_PORT = 5510
RULE_BROADCAST = f"Restaurant Pro - deteccion broadcast (UDP {BROADCAST_PORT})"
PROFILES = "Any"
# Solo equipos de la red local pueden conectarse (nunca desde internet).
REMOTE_ADDRESSES = ("LocalSubnet", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
STATUS_TIMEOUT = 25
APPLY_TIMEOUT = 120
ERROR_CANCELLED = 1223          # ERROR_CANCELLED: el usuario dijo «No» en UAC

CREATE_NO_WINDOW = 0x08000000


def is_windows() -> bool:
    return sys.platform.startswith("win")


def tcp_rule_name(port: int) -> str:
    return f"{RULE_TCP_PREFIX} (TCP {int(port)})"


def program_path() -> str:
    """Ejecutable al que se limita la regla (el .exe empaquetado o python)."""
    return str(Path(sys.executable).resolve())


def _ps_quote(value: str) -> str:
    """Cadena literal de PowerShell entre comillas simples."""
    return "'" + str(value).replace("'", "''") + "'"


# ----------------------------------------------------------------------
# Consulta (sin administrador)
# ----------------------------------------------------------------------

def status_script(port: int, ip: str = "") -> str:
    names = ", ".join(_ps_quote(n) for n in (tcp_rule_name(port), RULE_MDNS,
                                             RULE_BROADCAST))
    return f"""
$ErrorActionPreference = 'SilentlyContinue'
$out = @{{ rules = @{{}}; blocks = 0; category = '' }}
foreach ($n in @({names})) {{
  $r = Get-NetFirewallRule -DisplayName $n | Select-Object -First 1
  if ($r) {{
    $out.rules[$n] = @{{
      program = [string](($r | Get-NetFirewallApplicationFilter).Program)
      port    = [string](($r | Get-NetFirewallPortFilter).LocalPort)
      enabled = [string]$r.Enabled
      action  = [string]$r.Action
      profile = [string]$r.Profile
      remote  = [string]((($r | Get-NetFirewallAddressFilter).RemoteAddress) -join ',')
    }}
  }}
}}
$exe = {_ps_quote(program_path())}
$b = Get-NetFirewallApplicationFilter -Program $exe |
     Get-NetFirewallRule |
     Where-Object {{ $_.Direction -eq 'Inbound' -and $_.Action -eq 'Block' -and $_.Enabled -eq 'True' }}
$out.blocks = @($b).Count
$ip = {_ps_quote(ip)}
if ($ip) {{
  $a = Get-NetIPAddress -IPAddress $ip | Select-Object -First 1
  if ($a) {{
    $p = Get-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex | Select-Object -First 1
    if ($p) {{ $out.category = [string]$p.NetworkCategory }}
  }}
}}
$out | ConvertTo-Json -Compress -Depth 4
"""


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(str(path or ""))).strip()


def evaluate(raw: dict, port: int, program: Optional[str] = None) -> dict:
    """Convierte la salida JSON de `status_script` en un estado entendible."""
    program = program or program_path()
    rules = dict(raw.get("rules") or {})
    problems: list[str] = []

    def rule_ok(name: str, want_port: int) -> bool:
        rule = rules.get(name)
        if not rule:
            return False
        # Reglas antiguas (solo Privado/Dominio) no sirven si Windows marcó
        # la red como Pública: se ofrecen de nuevo. Sin «profile» en la
        # respuesta (versiones previas del estado) no se exige.
        profile = str(rule.get("profile", "Any") or "Any").lower()
        return (str(rule.get("enabled", "")).lower() == "true"
                and str(rule.get("action", "")).lower() == "allow"
                and _norm(rule.get("program", "")) == _norm(program)
                and str(rule.get("port", "")).strip() == str(int(want_port))
                and ("any" in profile or "public" in profile))

    tcp_ok = rule_ok(tcp_rule_name(port), port)
    mdns_ok = rule_ok(RULE_MDNS, MDNS_PORT)
    bcast_ok = rule_ok(RULE_BROADCAST, BROADCAST_PORT)
    blocks = int(raw.get("blocks") or 0)
    category = str(raw.get("category") or "")
    public = category.lower() == "public"
    if not tcp_ok:
        problems.append(f"falta permitir TCP {int(port)} (comandas)")
    if not mdns_ok:
        problems.append("falta permitir UDP 5353 (detección mDNS)")
    if not bcast_ok:
        problems.append(f"falta permitir UDP {BROADCAST_PORT} (detección por broadcast)")
    if blocks:
        problems.append(f"Windows tiene {blocks} regla(s) que BLOQUEAN este programa")
    # La red «Pública» ya NO es un problema: las reglas valen en cualquier
    # perfil, limitadas a la red local.
    ok = tcp_ok and mdns_ok and bcast_ok and not blocks
    if ok:
        message = (f"Firewall listo: TCP {int(port)}, UDP 5353 y UDP {BROADCAST_PORT} "
                   "permitidos para Restaurant Pro desde la red local "
                   "(Ethernet o WiFi).")
    else:
        message = "Firewall: " + "; ".join(problems) + "."
    return {"supported": True, "checked": True, "ok": ok, "tcp": tcp_ok,
            "mdns": mdns_ok, "broadcast": bcast_ok, "blocks": blocks, "category": category,
            "public": public, "port": int(port), "message": message}


def _run_powershell(script: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
         "Bypass", "-Command", script],
        capture_output=True, text=True, timeout=timeout,
        creationflags=CREATE_NO_WINDOW if is_windows() else 0)


def check_status(port: int, ip: str = "",
                 runner: Optional[Callable[[str, int], Any]] = None) -> dict:
    """Estado actual de las reglas (no requiere administrador)."""
    if runner is None and not is_windows():
        return {"supported": False, "checked": False, "ok": True,
                "message": "El firewall solo se configura en Windows.",
                "port": int(port)}
    runner = runner or _run_powershell
    try:
        proc = runner(status_script(port, ip), STATUS_TIMEOUT)
        text = (getattr(proc, "stdout", "") or "").strip()
        raw = json.loads(text.splitlines()[-1]) if text else {}
    except Exception as exc:  # noqa: BLE001
        return {"supported": True, "checked": False, "ok": False, "port": int(port),
                "message": f"No se pudo consultar el firewall ({exc})."}
    return evaluate(raw if isinstance(raw, dict) else {}, port)


# ----------------------------------------------------------------------
# Aplicar (con administrador, previa autorización del usuario)
# ----------------------------------------------------------------------

def apply_script(port: int, program: str, result_file: str, ip: str = "",
                 make_private: bool = False) -> str:
    private_block = ""
    if make_private and ip:
        private_block = f"""
  $a = Get-NetIPAddress -IPAddress {_ps_quote(ip)} -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($a) {{
    $p = Get-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex -ErrorAction SilentlyContinue
    if ($p -and [string]$p.NetworkCategory -eq 'Public') {{
      Set-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex -NetworkCategory Private
      $private = 1
    }}
  }}"""
    return f"""
$ErrorActionPreference = 'Stop'
$result = {_ps_quote(result_file)}
$exe = {_ps_quote(program)}
$remote = @({", ".join(_ps_quote(a) for a in REMOTE_ADDRESSES)})
$private = 0
try {{
  Get-NetFirewallRule -Group {_ps_quote(RULE_GROUP)} -ErrorAction SilentlyContinue | Remove-NetFirewallRule
  New-NetFirewallRule -DisplayName {_ps_quote(tcp_rule_name(port))} -Group {_ps_quote(RULE_GROUP)} `
    -Description 'Comandas de Restaurant Pro Movil (APK) en la red local.' `
    -Direction Inbound -Action Allow -Protocol TCP -LocalPort {int(port)} `
    -Program $exe -Profile {PROFILES} -RemoteAddress $remote | Out-Null
  New-NetFirewallRule -DisplayName {_ps_quote(RULE_MDNS)} -Group {_ps_quote(RULE_GROUP)} `
    -Description 'Deteccion automatica (mDNS) para que la APK encuentre esta PC.' `
    -Direction Inbound -Action Allow -Protocol UDP -LocalPort {MDNS_PORT} `
    -Program $exe -Profile {PROFILES} -RemoteAddress $remote | Out-Null
  New-NetFirewallRule -DisplayName {_ps_quote(RULE_BROADCAST)} -Group {_ps_quote(RULE_GROUP)} `
    -Description 'Deteccion por broadcast para que la APK encuentre esta PC (Ethernet o WiFi).' `
    -Direction Inbound -Action Allow -Protocol UDP -LocalPort {BROADCAST_PORT} `
    -Program $exe -Profile {PROFILES} -RemoteAddress $remote | Out-Null
  $n = 0
  $blocked = Get-NetFirewallApplicationFilter -Program $exe -ErrorAction SilentlyContinue |
             Get-NetFirewallRule -ErrorAction SilentlyContinue |
             Where-Object {{ $_.Direction -eq 'Inbound' -and $_.Action -eq 'Block' -and $_.Enabled -eq 'True' }}
  foreach ($b in @($blocked)) {{ Disable-NetFirewallRule -Name $b.Name; $n++ }}{private_block}
  Set-Content -LiteralPath $result -Value ("OK " + $n + " " + $private) -Encoding UTF8
}} catch {{
  Set-Content -LiteralPath $result -Value ("ERROR " + $_.Exception.Message) -Encoding UTF8
  exit 1
}}
"""


def _shell_execute_elevated(script_path: str, timeout: int) -> int:
    """Ejecuta PowerShell con «Ejecutar como administrador» (aviso UAC) y
    espera. Devuelve el código de salida o ERROR_CANCELLED si se rechazó."""
    import ctypes
    from ctypes import wintypes

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong),
            ("hwnd", wintypes.HWND), ("lpVerb", wintypes.LPCWSTR),
            ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
            ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int),
            ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
            ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
            ("dwHotKey", wintypes.DWORD), ("hIconOrMonitor", wintypes.HANDLE),
            ("hProcess", wintypes.HANDLE)]

    SEE_MASK_NOCLOSEPROCESS = 0x00000040
    SEE_MASK_NO_CONSOLE = 0x00008000
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NO_CONSOLE
    info.lpVerb = "runas"
    info.lpFile = "powershell.exe"
    info.lpParameters = (f'-NoProfile -NonInteractive -ExecutionPolicy Bypass '
                         f'-WindowStyle Hidden -File "{script_path}"')
    info.nShow = 0
    shell32 = ctypes.windll.shell32
    kernel32 = ctypes.windll.kernel32
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        return int(kernel32.GetLastError() or ERROR_CANCELLED)
    try:
        kernel32.WaitForSingleObject(info.hProcess, int(timeout * 1000))
        code = wintypes.DWORD(0)
        kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
        return int(code.value)
    finally:
        kernel32.CloseHandle(info.hProcess)


def apply_rules(port: int, ip: str = "", make_private: bool = False,
                elevate: Optional[Callable[[str, int], int]] = None,
                program: Optional[str] = None) -> dict:
    """Crea las reglas. Requiere que el usuario acepte el aviso de Windows."""
    if elevate is None and not is_windows():
        return {"ok": False, "message": "El firewall solo se configura en Windows."}
    elevate = elevate or _shell_execute_elevated
    workdir = Path(tempfile.mkdtemp(prefix="restpro_fw_"))
    script = workdir / "reglas_firewall.ps1"
    result = workdir / "resultado.txt"
    try:
        # BOM UTF-8: PowerShell 5 lee bien rutas con acentos/ñ
        script.write_text(apply_script(port, program or program_path(), str(result),
                                       ip, make_private), encoding="utf-8-sig")
        code = elevate(str(script), APPLY_TIMEOUT)
        if code == ERROR_CANCELLED:
            return {"ok": False, "cancelled": True,
                    "message": "Se canceló el permiso de administrador; no se "
                               "cambió el firewall. La conexión manual por IP "
                               "puede seguir bloqueada."}
        text = ""
        for _ in range(20):                    # el archivo puede tardar un instante
            if result.exists():
                text = result.read_text(encoding="utf-8-sig", errors="replace").strip()
                if text:
                    break
            time.sleep(0.1)
        if text.startswith("OK"):
            parts = text.split()
            unblocked = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            private = len(parts) > 2 and parts[2] == "1"
            extra = []
            if unblocked:
                extra.append(f"se desactivaron {unblocked} regla(s) de bloqueo antiguas")
            if private:
                extra.append("la red quedó como «Privada»")
            return {"ok": True, "unblocked": unblocked, "private": private,
                    "message": (f"Firewall configurado: TCP {int(port)}, UDP 5353 y "
                                f"UDP {BROADCAST_PORT} permitidos para Restaurant Pro "
                                "desde la red local"
                                + (" (" + "; ".join(extra) + ")" if extra else "") + ".")}
        detail = text[6:] if text.startswith("ERROR") else (text or f"código {code}")
        return {"ok": False, "message": f"No se pudo configurar el firewall: {detail}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"No se pudo configurar el firewall: {exc}"}
    finally:
        for f in (script, result):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            workdir.rmdir()
        except OSError:
            pass


def run_async(fn: Callable[[], dict], done: Callable[[dict], None]) -> threading.Thread:
    """Ejecuta `fn` en segundo plano (la interfaz no se congela)."""
    def work() -> None:
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "message": str(exc)}
        done(result)

    thread = threading.Thread(target=work, name="FirewallTask", daemon=True)
    thread.start()
    return thread
