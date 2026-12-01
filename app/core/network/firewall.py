"""Reglas del Firewall de Windows para la APK (comandas TCP + detección).

NUNCA se aplican en silencio: las crea el INSTALADOR (que ya corre como
administrador, casilla «Permitir que los teléfonos se conecten a esta PC»)
o el programa después de preguntar al usuario, y entonces Windows muestra su
propio aviso de administrador (UAC). Nunca se desactiva el firewall.

Reglas (entrantes, perfiles Privado y Público, solo desde la RED LOCAL:
«LocalSubnet» + 10/8, 172.16/12, 192.168/16; nunca desde internet). Se crean
con ``netsh advfirewall`` y los MISMOS comandos los usa el instalador:
    * «Restaurant Pro»            el programa (RestaurantePro.exe)
    * «Restaurant Pro TCP»        TCP 5510-5515 (puerto normal + alternos)
    * «Restaurant Pro mDNS»       UDP 5353 (detección automática)
    * «Restaurant Pro broadcast»  UDP 5510 (detección por broadcast)
    * «Restaurant Pro TCP <n>»    solo si se eligió a mano un puerto fuera
                                  de 5510-5515
Además, si Windows guardó reglas de BLOQUEO para este programa (por pulsar
«Cancelar» en su aviso la primera vez) se DESACTIVAN (no se borran), porque
un bloqueo gana a cualquier permiso. Las reglas de versiones anteriores
(grupo «Restaurant Pro», «Restaurant Pro - comandas (TCP n)»…) se reemplazan.

Si la red activa es «Pública», se ofrece (aparte, con confirmación + UAC)
``Set-NetConnectionProfile -NetworkCategory Private``. No es obligatorio:
las reglas ya valen en redes públicas.

El estado se consulta sin administrador (PowerShell Get-NetFirewallRule,
salida JSON independiente del idioma de Windows).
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

RULE_PROGRAM = "Restaurant Pro"
RULE_TCP = "Restaurant Pro TCP"
RULE_MDNS = "Restaurant Pro mDNS"
RULE_BROADCAST = "Restaurant Pro broadcast"
TCP_RANGE = (5510, 5515)
TCP_RANGE_TEXT = f"{TCP_RANGE[0]}-{TCP_RANGE[1]}"
MDNS_PORT = 5353
BROADCAST_PORT = 5510
PROFILES = "private,public"
# Solo equipos de la red local pueden conectarse (nunca desde internet).
REMOTE_ADDRESSES = ("LocalSubnet", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
REMOTE_TEXT = ",".join(REMOTE_ADDRESSES)
# Reglas de versiones anteriores (se borran al reconfigurar).
LEGACY_GROUP = "Restaurant Pro"
LEGACY_PREFIX = "Restaurant Pro - "
STATUS_TIMEOUT = 25
APPLY_TIMEOUT = 120
ERROR_CANCELLED = 1223          # ERROR_CANCELLED: el usuario dijo «No» en UAC

CREATE_NO_WINDOW = 0x08000000
CATEGORY_LABELS = {"private": "Privada", "public": "Pública",
                   "domainauthenticated": "Dominio"}


def is_windows() -> bool:
    return sys.platform.startswith("win")


def port_in_range(port: int) -> bool:
    return TCP_RANGE[0] <= int(port) <= TCP_RANGE[1]


def tcp_rule_name(port: int) -> str:
    """Regla que cubre ese puerto TCP (la del rango o la extra)."""
    return RULE_TCP if port_in_range(port) else f"{RULE_TCP} {int(port)}"


def program_path() -> str:
    """Ejecutable al que se limita la regla (el .exe empaquetado o python)."""
    return str(Path(sys.executable).resolve())


def _ps_quote(value: str) -> str:
    """Cadena literal de PowerShell entre comillas simples."""
    return "'" + str(value).replace("'", "''") + "'"


def profiles_for(category: str = "") -> str:
    """Perfiles de las reglas: Privado+Público (y Dominio si la PC está en
    un dominio, para que la regla valga en la red activa)."""
    if str(category or "").lower().startswith("domain"):
        return PROFILES + ",domain"
    return PROFILES


# ----------------------------------------------------------------------
# Comandos netsh (los mismos en el programa y en el instalador)
# ----------------------------------------------------------------------

def netsh_add_args(program: str, port: Optional[int] = None,
                   profiles: str = PROFILES) -> list[list[str]]:
    """Argumentos de ``netsh`` para crear las reglas (uno por regla)."""
    base = ["advfirewall", "firewall", "add", "rule"]
    common = ["dir=in", "action=allow", "enable=yes", f"profile={profiles}",
              f"remoteip={REMOTE_TEXT}"]
    cmds = [
        base + [f"name={RULE_PROGRAM}", f"program={program}"] + common,
        base + [f"name={RULE_TCP}", "protocol=TCP", f"localport={TCP_RANGE_TEXT}"] + common,
        base + [f"name={RULE_MDNS}", "protocol=UDP", f"localport={MDNS_PORT}"] + common,
        base + [f"name={RULE_BROADCAST}", "protocol=UDP",
                f"localport={BROADCAST_PORT}"] + common,
    ]
    if port is not None and not port_in_range(port):
        cmds.append(base + [f"name={tcp_rule_name(port)}", "protocol=TCP",
                            f"localport={int(port)}"] + common)
    return cmds


def netsh_delete_args(port: Optional[int] = None) -> list[list[str]]:
    names = [RULE_PROGRAM, RULE_TCP, RULE_MDNS, RULE_BROADCAST]
    if port is not None and not port_in_range(port):
        names.append(tcp_rule_name(port))
    return [["advfirewall", "firewall", "delete", "rule", f"name={n}"] for n in names]


def netsh_command_line(args: list[str]) -> str:
    """Una línea «netsh …» con comillas donde hace falta (para documentar y
    para el instalador)."""
    parts = []
    for arg in args:
        if " " in arg and "=" in arg:
            key, _, value = arg.partition("=")
            parts.append(f'{key}="{value}"')
        else:
            parts.append(arg)
    return "netsh " + " ".join(parts)


# ----------------------------------------------------------------------
# Consulta (sin administrador)
# ----------------------------------------------------------------------

def _rule_names(port: int) -> list[str]:
    names = [RULE_PROGRAM, RULE_TCP, RULE_MDNS, RULE_BROADCAST]
    if not port_in_range(port):
        names.append(tcp_rule_name(port))
    return names


def status_script(port: int, ip: str = "") -> str:
    names = ", ".join(_ps_quote(n) for n in _rule_names(port))
    return f"""
$ErrorActionPreference = 'SilentlyContinue'
$out = @{{ rules = @{{}}; blocks = 0; category = '' }}
foreach ($n in @({names})) {{
  $all = @(Get-NetFirewallRule -DisplayName $n | Where-Object {{ $_.Direction -eq 'Inbound' }})
  $r = $all | Where-Object {{ $_.Enabled -eq 'True' -and $_.Action -eq 'Allow' }} | Select-Object -First 1
  if (-not $r) {{ $r = $all | Select-Object -First 1 }}
  if ($r) {{
    $out.rules[$n] = @{{
      program = [string](($r | Get-NetFirewallApplicationFilter).Program)
      port    = [string]((($r | Get-NetFirewallPortFilter).LocalPort) -join ',')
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


def _profile_covers(profile: str, category: str) -> bool:
    profile = str(profile or "").lower()
    if not profile or "any" in profile:
        return True
    cat = str(category or "").lower()
    if cat.startswith("domain"):
        return "domain" in profile
    if cat == "private":
        return "private" in profile
    # Pública o desconocida: hace falta Público (Windows suele marcar así
    # una red nueva, sobre todo por cable)
    return "public" in profile


def evaluate(raw: dict, port: int, program: Optional[str] = None) -> dict:
    """Convierte la salida JSON de `status_script` en un estado entendible."""
    program = program or program_path()
    rules = dict(raw.get("rules") or {})
    category = str(raw.get("category") or "")

    def rule_ok(name: str, want_port: str = "", want_program: str = "") -> bool:
        rule = rules.get(name)
        if not rule:
            return False
        if str(rule.get("enabled", "")).lower() != "true":
            return False
        if str(rule.get("action", "")).lower() != "allow":
            return False
        if not _profile_covers(str(rule.get("profile", "Any") or "Any"), category):
            return False
        if want_port and str(rule.get("port", "")).replace(" ", "") != want_port:
            return False
        if want_program and _norm(rule.get("program", "")) != _norm(want_program):
            return False
        return True

    program_ok = rule_ok(RULE_PROGRAM, want_program=program)
    range_ok = rule_ok(RULE_TCP, TCP_RANGE_TEXT)
    if port_in_range(port):
        tcp_ok = range_ok
    else:
        tcp_ok = rule_ok(tcp_rule_name(port), str(int(port)))
    mdns_ok = rule_ok(RULE_MDNS, str(MDNS_PORT))
    bcast_ok = rule_ok(RULE_BROADCAST, str(BROADCAST_PORT))
    blocks = int(raw.get("blocks") or 0)
    public = category.lower() == "public"
    problems: list[str] = []
    if not program_ok:
        problems.append("falta permitir el programa")
    if not tcp_ok:
        problems.append(f"falta permitir TCP {int(port)} (comandas)")
    if not mdns_ok:
        problems.append("falta permitir UDP 5353 (detección mDNS)")
    if not bcast_ok:
        problems.append(f"falta permitir UDP {BROADCAST_PORT} (detección por broadcast)")
    if blocks:
        problems.append(f"Windows tiene {blocks} regla(s) que BLOQUEAN este programa")
    ok = program_ok and tcp_ok and mdns_ok and bcast_ok and not blocks
    if ok:
        message = (f"Firewall listo: Restaurant Pro, TCP {int(port)}, UDP 5353 y "
                   f"UDP {BROADCAST_PORT} permitidos desde la red local.")
    else:
        message = "Firewall: " + "; ".join(problems) + "."
    return {"supported": True, "checked": True, "ok": ok, "program": program_ok,
            "tcp": tcp_ok, "mdns": mdns_ok, "broadcast": bcast_ok, "blocks": blocks,
            "category": category,
            "categoryLabel": CATEGORY_LABELS.get(category.lower(), ""),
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

def _ps_args(args: list[str]) -> str:
    return " ".join(_ps_quote(a) for a in args)


def _private_block(ip: str) -> str:
    return f"""
  $a = Get-NetIPAddress -IPAddress {_ps_quote(ip)} -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($a) {{
    $p = Get-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex -ErrorAction SilentlyContinue
    if ($p -and [string]$p.NetworkCategory -eq 'Public') {{
      Set-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex -NetworkCategory Private
      $private = 1
    }}
  }}"""


def apply_script(port: int, program: str, result_file: str, ip: str = "",
                 make_private: bool = False, category: str = "") -> str:
    deletes = "\n".join(f"  & netsh {_ps_args(a)} | Out-Null"
                        for a in netsh_delete_args(port))
    adds = "\n".join(
        f"  & netsh {_ps_args(a)} | Out-Null\n"
        f"  if ($LASTEXITCODE -ne 0) {{ throw ('netsh no pudo crear la regla ' + "
        f"{_ps_quote(a[4][5:])}) }}"
        for a in netsh_add_args(program, port, profiles_for(category)))
    private_block = _private_block(ip) if make_private and ip else ""
    return f"""
$ErrorActionPreference = 'Stop'
$result = {_ps_quote(result_file)}
$exe = {_ps_quote(program)}
$private = 0
try {{
  # reglas de versiones anteriores (grupo / nombres «Restaurant Pro - …»)
  Get-NetFirewallRule -Group {_ps_quote(LEGACY_GROUP)} -ErrorAction SilentlyContinue | Remove-NetFirewallRule
  Get-NetFirewallRule -DisplayName {_ps_quote(LEGACY_PREFIX + "*")} -ErrorAction SilentlyContinue | Remove-NetFirewallRule
{deletes}
{adds}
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


def private_script(ip: str, result_file: str) -> str:
    """Solo marca como «Privada» la red de esa IP (con confirmación + UAC)."""
    return f"""
$ErrorActionPreference = 'Stop'
$result = {_ps_quote(result_file)}
$private = 0
try {{{_private_block(ip)}
  Set-Content -LiteralPath $result -Value ("OK 0 " + $private) -Encoding UTF8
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


def _run_elevated(script_text: str, elevate: Callable[[str, int], int]) -> tuple[int, str]:
    """Escribe el script, lo ejecuta con UAC y devuelve (código, resultado)."""
    workdir = Path(tempfile.mkdtemp(prefix="restpro_fw_"))
    script = workdir / "reglas_firewall.ps1"
    result = workdir / "resultado.txt"
    try:
        # BOM UTF-8: PowerShell 5 lee bien rutas con acentos/ñ
        script.write_text(script_text.replace("@@RESULT@@", str(result)),
                          encoding="utf-8-sig")
        code = elevate(str(script), APPLY_TIMEOUT)
        text = ""
        if code != ERROR_CANCELLED:
            for _ in range(20):                # el archivo puede tardar un instante
                if result.exists():
                    text = result.read_text(encoding="utf-8-sig", errors="replace").strip()
                    if text:
                        break
                time.sleep(0.1)
        return code, text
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


_CANCELLED = {"ok": False, "cancelled": True,
              "message": "Se canceló el permiso de administrador; no se cambió nada."}


def apply_rules(port: int, ip: str = "", make_private: bool = False,
                elevate: Optional[Callable[[str, int], int]] = None,
                program: Optional[str] = None, category: str = "") -> dict:
    """Crea las reglas. Requiere que el usuario acepte el aviso de Windows."""
    if elevate is None and not is_windows():
        return {"ok": False, "message": "El firewall solo se configura en Windows."}
    elevate = elevate or _shell_execute_elevated
    try:
        code, text = _run_elevated(
            apply_script(port, program or program_path(), "@@RESULT@@", ip,
                         make_private, category), elevate)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"No se pudo configurar el firewall: {exc}"}
    if code == ERROR_CANCELLED:
        return dict(_CANCELLED, message="Se canceló el permiso de administrador; no se "
                    "cambió el firewall. Los teléfonos pueden seguir sin encontrar "
                    "esta PC.")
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
                "message": (f"Firewall configurado: Restaurant Pro, TCP {int(port)}, "
                            f"UDP 5353 y UDP {BROADCAST_PORT} permitidos desde la red "
                            "local" + (" (" + "; ".join(extra) + ")" if extra else "")
                            + ".")}
    detail = text[6:] if text.startswith("ERROR") else (text or f"código {code}")
    return {"ok": False, "message": f"No se pudo configurar el firewall: {detail}"}


def set_network_private(ip: str,
                        elevate: Optional[Callable[[str, int], int]] = None) -> dict:
    """Marca como «Privada» la red de la IP del servidor (UAC)."""
    if elevate is None and not is_windows():
        return {"ok": False, "message": "Solo disponible en Windows."}
    if not ip:
        return {"ok": False, "message": "Esta PC no está conectada a la red local."}
    elevate = elevate or _shell_execute_elevated
    try:
        code, text = _run_elevated(private_script(ip, "@@RESULT@@"), elevate)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"No se pudo cambiar la red: {exc}"}
    if code == ERROR_CANCELLED:
        return dict(_CANCELLED)
    if text.startswith("OK"):
        changed = text.split()[-1] == "1"
        return {"ok": True, "private": changed,
                "message": ("La red quedó como «Privada»." if changed
                            else "La red ya no estaba como «Pública».")}
    detail = text[6:] if text.startswith("ERROR") else (text or f"código {code}")
    return {"ok": False, "message": f"No se pudo cambiar la red: {detail}"}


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
