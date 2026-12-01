"""Firewall de Windows: reglas netsh para los teléfonos (programa y TCP 5510-5515).

Aquí se prueba la lógica con dobles (en Linux). La prueba REAL contra el
firewall de Windows corre en CI: scripts/prueba_firewall_windows.py.
"""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from app.core.network import firewall as fw

EXE = r"C:\Restaurant Pro\RestaurantePro.exe"


def _raw(tcp=True, mdns=True, port=5510, program=EXE, blocks=0, category="Private",
         bcast=True, profile="Private, Public", prog=True):
    """Salida simulada de status_script (como la devuelve PowerShell)."""
    rules = {}
    common = {"enabled": "True", "action": "Allow", "profile": profile,
              "remote": "LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"}
    if prog:
        rules[fw.RULE_PROGRAM] = dict(common, program=program, port="Any")
    if tcp:
        rules[fw.RULE_TCP] = dict(common, program="Any", port="5510-5515")
        if not fw.port_in_range(port):
            rules[fw.tcp_rule_name(port)] = dict(common, program="Any", port=str(port))
    if mdns:
        rules[fw.RULE_MDNS] = dict(common, program="Any", port="5353")
    if bcast:
        rules[fw.RULE_BROADCAST] = dict(common, program="Any", port="5510")
    return {"rules": rules, "blocks": blocks, "category": category}


class TestEvaluate:
    def test_all_good(self):
        st = fw.evaluate(_raw(), 5510, EXE)
        assert st["ok"] is True and st["tcp"] and st["program"]
        assert "listo" in st["message"]
        assert st["categoryLabel"] == "Privada" and st["public"] is False

    def test_missing_rules(self):
        st = fw.evaluate(_raw(tcp=False, mdns=False), 5510, EXE)
        assert st["ok"] is False
        assert "TCP 5510" in st["message"] and "UDP" not in st["message"]

    @pytest.mark.parametrize("port", [5510, 5511, 5512, 5513, 5514, 5515])
    def test_fallback_ports_are_covered_by_the_range_rule(self, port):
        assert fw.tcp_rule_name(port) == "Restaurant Pro TCP"
        assert fw.evaluate(_raw(port=5510), port, EXE)["tcp"] is True

    def test_manual_port_outside_range_needs_its_own_rule(self):
        assert fw.tcp_rule_name(6000) == "Restaurant Pro TCP 6000"
        st = fw.evaluate(_raw(port=5510), 6000, EXE)        # solo existe el rango
        assert st["tcp"] is False and st["ok"] is False
        assert fw.evaluate(_raw(port=6000), 6000, EXE)["ok"] is True

    def test_program_rule_for_other_exe_does_not_count(self):
        # carpeta portable movida: la regla apunta al .exe viejo
        st = fw.evaluate(_raw(program=r"D:\viejo\RestaurantePro.exe"), 5510, EXE)
        assert st["program"] is False and st["ok"] is False
        # las reglas por puerto siguen valiendo (no dependen de la ruta)
        assert st["tcp"] is True

    def test_path_case_insensitive_on_windows_style(self, monkeypatch):
        monkeypatch.setattr(fw.os.path, "normcase", lambda p: p.lower())
        st = fw.evaluate(_raw(program=EXE.upper()), 5510, EXE)
        assert st["ok"] is True

    def test_disabled_or_block_rule(self):
        raw = _raw()
        raw["rules"][fw.RULE_PROGRAM]["enabled"] = "False"
        assert fw.evaluate(raw, 5510, EXE)["program"] is False
        raw = _raw()
        raw["rules"][fw.RULE_TCP]["action"] = "Block"
        assert fw.evaluate(raw, 5510, EXE)["tcp"] is False

    def test_windows_block_rules_reported(self):
        st = fw.evaluate(_raw(blocks=2), 5510, EXE)
        assert st["ok"] is False and st["blocks"] == 2
        assert "BLOQUEAN" in st["message"]

    def test_public_network_works_with_private_public_rules(self):
        st = fw.evaluate(_raw(category="Public"), 5510, EXE)
        assert st["ok"] is True and st["public"] is True
        assert st["categoryLabel"] == "Pública"

    def test_rules_must_cover_the_ACTIVE_profile(self):
        # reglas antiguas solo Privado/Dominio con la red en «Pública»
        st = fw.evaluate(_raw(profile="Domain, Private", category="Public"), 5510, EXE)
        assert st["ok"] is False and st["tcp"] is False and st["program"] is False
        # en red Privada sí sirven
        assert fw.evaluate(_raw(profile="Private", category="Private"), 5510, EXE)["ok"]
        # dominio: hace falta el perfil Dominio
        assert not fw.evaluate(_raw(category="DomainAuthenticated"), 5510, EXE)["ok"]
        assert fw.evaluate(_raw(profile="Any", category="DomainAuthenticated"), 5510, EXE)["ok"]

    def test_unknown_category_requires_public(self):
        assert not fw.evaluate(_raw(profile="Private", category=""), 5510, EXE)["ok"]
        assert fw.evaluate(_raw(category=""), 5510, EXE)["ok"]

    def test_obsolete_discovery_rules_are_not_required(self):
        st = fw.evaluate(_raw(mdns=False, bcast=False), 5510, EXE)
        assert st["ok"] is True
        assert "mdns" not in st and "broadcast" not in st
        assert "5353" not in st["message"]

    def test_missing_program_rule(self):
        st = fw.evaluate(_raw(prog=False), 5510, EXE)
        assert st["ok"] is False and "programa" in st["message"]


class TestNetshCommands:
    """Los MISMOS comandos netsh que pide la especificación (y el instalador)."""

    def test_exact_rules(self):
        lines = [fw.netsh_command_line(a) for a in fw.netsh_add_args(EXE)]
        lan = "remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
        common = f"dir=in action=allow enable=yes profile=private,public {lan}"
        assert lines == [
            f'netsh advfirewall firewall add rule name="Restaurant Pro" '
            f'program="{EXE}" {common}',
            f'netsh advfirewall firewall add rule name="Restaurant Pro TCP" '
            f'protocol=TCP localport=5510-5515 {common}',
        ]

    def test_manual_port_adds_extra_rule(self):
        args = fw.netsh_add_args(EXE, 6000)
        assert len(args) == 3
        assert "name=Restaurant Pro TCP 6000" in args[-1] and "localport=6000" in args[-1]
        assert len(fw.netsh_add_args(EXE, 5513)) == 2          # cubierto por el rango

    def test_never_disables_the_firewall_or_opens_to_internet(self):
        everything = " ".join(" ".join(a) for a in fw.netsh_add_args(EXE, 6000))
        assert "state off" not in everything and "set allprofiles" not in everything
        assert "remoteip=any" not in everything.lower()
        script = fw.apply_script(6000, EXE, "r.txt")
        assert "allprofiles" not in script.lower() and "state off" not in script.lower()
        assert "Set-NetFirewallProfile" not in script

    def test_no_udp_rules_anymore(self):
        everything = " ".join(" ".join(a) for a in fw.netsh_add_args(EXE))
        assert "protocol=UDP" not in everything and "5353" not in everything

    def test_delete_commands(self):
        names = [a[-1] for a in fw.netsh_delete_args(6000)]
        assert names == ["name=Restaurant Pro", "name=Restaurant Pro TCP",
                         "name=Restaurant Pro mDNS", "name=Restaurant Pro broadcast",
                         "name=Restaurant Pro TCP 6000"]

    def test_domain_profile_added_only_on_domain_networks(self):
        assert fw.profiles_for("Public") == "private,public"
        assert fw.profiles_for("DomainAuthenticated") == "private,public,domain"


class TestScripts:
    def test_apply_script_contents(self):
        script = fw.apply_script(5599, EXE, r"C:\Temp\r.txt", ip="192.168.1.20")
        # usa netsh con los mismos argumentos (comillas de PowerShell)
        assert "& netsh 'advfirewall' 'firewall' 'add' 'rule' 'name=Restaurant Pro TCP' " \
               "'protocol=TCP' 'localport=5510-5515'" in script
        assert "'name=Restaurant Pro TCP 5599'" in script and "'localport=5599'" in script
        assert "'localport=5353'" not in script
        # las reglas viejas de detección automática se borran
        assert "'delete' 'rule' 'name=Restaurant Pro mDNS'" in script
        assert "'delete' 'rule' 'name=Restaurant Pro broadcast'" in script
        assert f"'program={EXE}'" in script
        assert script.count("'profile=private,public'") == 3
        assert "$LASTEXITCODE" in script
        assert f"$exe = '{EXE}'" in script
        # reemplaza reglas de versiones anteriores (grupo / «Restaurant Pro - …»)
        assert "Get-NetFirewallRule -Group 'Restaurant Pro'" in script
        assert "-DisplayName 'Restaurant Pro - *'" in script
        # bloqueos de Windows: se desactivan, nunca se borran
        assert "Disable-NetFirewallRule" in script
        assert script.count("Remove-NetFirewallRule") == 2
        # sin «marcar red privada» si no se pidió
        assert "Set-NetConnectionProfile" not in script

    def test_make_private_only_when_requested(self):
        script = fw.apply_script(5510, EXE, "r.txt", ip="192.168.1.20", make_private=True)
        assert "Set-NetConnectionProfile" in script
        assert "-NetworkCategory Private" in script
        assert "'192.168.1.20'" in script
        assert "-eq 'Public'" in script

    def test_private_script_only_changes_category(self):
        script = fw.private_script("192.168.1.20", "r.txt")
        assert "Set-NetConnectionProfile" in script and "-NetworkCategory Private" in script
        assert "netsh" not in script and "Firewall" not in script

    def test_quotes_are_escaped(self):
        weird = r"C:\Bob's Café\RestaurantePro.exe"
        script = fw.apply_script(5510, weird, "r.txt")
        assert "'C:\\Bob''s Café\\RestaurantePro.exe'" in script

    def test_status_script_is_read_only(self):
        script = fw.status_script(5510, "192.168.1.20")
        for verb in ("New-NetFirewallRule", "Remove-NetFirewallRule",
                     "Disable-NetFirewallRule", "Set-NetConnectionProfile", "netsh"):
            assert verb not in script
        assert "ConvertTo-Json" in script
        assert "'Restaurant Pro TCP'" in script and "'Restaurant Pro mDNS'" not in script
        assert "'Restaurant Pro TCP 6000'" in fw.status_script(6000)


class TestInstaller:
    """El instalador (Inno Setup) crea y borra las MISMAS reglas."""

    ISS = __import__("pathlib").Path(__file__).resolve().parents[1] / "installer" / \
        "RestaurantePro.iss"

    @staticmethod
    def _tokens(params: str) -> list[str]:
        import shlex

        return shlex.split(params.replace('""', '"'), posix=True)

    def _run_lines(self, section: str) -> list[list[str]]:
        text = self.ISS.read_text(encoding="utf-8-sig")
        body = text.split(f"[{section}]")[1].split("\n[")[0]
        out = []
        for line in body.splitlines():
            if "netsh.exe" in line and "Parameters:" in line:
                params = line.split('Parameters: "')[1].rsplit('";', 1)[0]
                out.append(self._tokens(params))
        return out

    def test_firewall_task_checked_by_default(self):
        text = self.ISS.read_text(encoding="utf-8-sig")
        assert 'Description: "Permitir que los teléfonos se conecten a esta PC"' in text
        task = [ln for ln in text.splitlines() if ln.startswith("Name: firewall")][0]
        assert "unchecked" not in task
        assert "PrivilegesRequired=admin" in text

    def test_install_uses_same_rules_as_the_program(self):
        program = "{app}\\RestaurantePro.exe"
        expected = [a for a in fw.netsh_add_args(program)]
        got = [t for t in self._run_lines("Run") if "add" in t]
        assert got == expected
        deletes = [t for t in self._run_lines("Run") if "delete" in t]
        assert deletes == fw.netsh_delete_args()      # reinstalar no duplica

    def test_uninstall_deletes_them(self):
        assert self._run_lines("UninstallRun") == fw.netsh_delete_args()


class TestCheckStatus:
    def test_parses_runner_json(self, monkeypatch):
        monkeypatch.setattr(fw, "program_path", lambda: EXE)
        out = json.dumps(_raw())
        st = fw.check_status(5510, "192.168.1.20",
                             runner=lambda script, t: SimpleNamespace(stdout="aviso\n" + out))
        assert st["ok"] is True and st["checked"] is True

    def test_runner_error(self):
        def boom(script, t):
            raise OSError("powershell no encontrado")

        st = fw.check_status(5510, runner=boom)
        assert st["checked"] is False and st["ok"] is False
        assert "powershell" in st["message"]

    def test_non_windows(self, monkeypatch):
        monkeypatch.setattr(fw, "is_windows", lambda: False)
        st = fw.check_status(5510)
        assert st["supported"] is False


class TestApply:
    def _elevate_writing(self, text, code=0, seen=None):
        def elevate(script_path, timeout):
            content = open(script_path, encoding="utf-8-sig").read()
            if seen is not None:
                seen.append(content)
            result = content.split("$result = '")[1].split("'")[0]
            if text is not None:
                with open(result, "w", encoding="utf-8") as fh:
                    fh.write(text)
            return code
        return elevate

    def test_success_and_cleanup(self, tmp_path):
        seen: list = []
        r = fw.apply_rules(5510, "192.168.1.20",
                           elevate=self._elevate_writing("OK 1 0", seen=seen), program=EXE)
        assert r["ok"] is True and r["unblocked"] == 1
        assert "TCP 5510" in r["message"] and "bloqueo" in r["message"]
        script_path = seen[0].split("$result = '")[1].split("'")[0]
        import os
        assert not os.path.exists(script_path)        # temporales borrados

    def test_cancelled_uac(self):
        r = fw.apply_rules(5510, elevate=self._elevate_writing(None, fw.ERROR_CANCELLED),
                           program=EXE)
        assert r["ok"] is False and r["cancelled"] is True
        assert "canceló" in r["message"]

    def test_script_error(self):
        r = fw.apply_rules(5510, elevate=self._elevate_writing("ERROR Acceso denegado", 1),
                           program=EXE)
        assert r["ok"] is False and "Acceso denegado" in r["message"]

    def test_private_flag_reported(self):
        r = fw.apply_rules(5510, "192.168.1.20", make_private=True,
                           elevate=self._elevate_writing("OK 0 1"), program=EXE)
        assert r["ok"] is True and r["private"] is True and "Privada" in r["message"]

    def test_non_windows(self, monkeypatch):
        monkeypatch.setattr(fw, "is_windows", lambda: False)
        assert fw.apply_rules(5510)["ok"] is False


# ----------------------------------------------------------------------
# Controlador: aviso al iniciar y aplicar
# ----------------------------------------------------------------------

class FakeServer:
    port = 5510
    confirmed_ip = ""

    def is_running(self):
        return True


@pytest.fixture()
def controller(db, bus, settings, tmp_path, monkeypatch, qapp):
    from app.bridge.controllers import ComandaController
    from app.context import ctx as app_ctx
    from app.context import init_context
    from app.core.backup import BackupManager
    from app.core.security import SecurityManager
    from app.core.services.comanda_service import ComandaService

    init_context(settings=settings, db=db, bus=bus,
                 security=SecurityManager(tmp_path / "s.key"),
                 backup=BackupManager(db_path=lambda: tmp_path / "t.db",
                                      backup_dir=lambda: tmp_path / "b", keep=3),
                 printer=None, catalog=None, inventory=None, shopping=None,
                 alerts=None, sales=None, stats=None, comandas=ComandaService(db, bus))
    app_ctx.comanda_server = FakeServer()
    monkeypatch.setattr(fw, "is_windows", lambda: True)
    monkeypatch.delenv("RESTPRO_SMOKE", raising=False)
    ctrl = ComandaController(app_ctx)
    yield ctrl
    app_ctx.comanda_server = None


def _pump(qapp, cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        qapp.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return cond()


def test_startup_prompts_when_rules_missing(controller, monkeypatch, qapp):
    monkeypatch.setattr(fw, "check_status", lambda port, ip="": fw.evaluate(
        _raw(tcp=False), port, EXE))
    prompts = []
    controller.firewallPrompt.connect(lambda st: prompts.append(st))
    controller.startup_firewall_check()
    assert _pump(qapp, lambda: prompts)
    assert prompts[0]["tcp"] is False
    assert controller.firewall["checked"] is True and controller.firewall["busy"] is False


def test_startup_silent_when_ok_or_disabled(controller, monkeypatch, qapp, settings):
    calls = []

    def status(port, ip=""):
        calls.append(port)
        return fw.evaluate(_raw(), port, EXE)

    monkeypatch.setattr(fw, "check_status", status)
    prompts = []
    controller.firewallPrompt.connect(lambda st: prompts.append(st))
    controller.startup_firewall_check()
    assert _pump(qapp, lambda: controller.firewall.get("checked"))
    assert prompts == []
    # «No volver a preguntar»: ni siquiera consulta
    controller.set_firewall_prompt(False)
    assert settings.get("comandas.firewall_prompt") is False
    calls.clear()
    controller.startup_firewall_check()
    qapp.processEvents()
    assert calls == []


def test_startup_skipped_off_windows(controller, monkeypatch, qapp):
    monkeypatch.setattr(fw, "is_windows", lambda: False)
    monkeypatch.setattr(fw, "check_status",
                        lambda *a, **k: pytest.fail("no debe consultar"))
    controller.startup_firewall_check()
    qapp.processEvents()


def test_apply_runs_in_background_and_rechecks(controller, monkeypatch, qapp):
    applied = []
    monkeypatch.setattr(fw, "apply_rules", lambda port, ip="", make_private=False, **k: {
        "ok": True, "message": f"Firewall configurado TCP {port}", "mp": make_private})
    monkeypatch.setattr(fw, "check_status", lambda port, ip="": fw.evaluate(
        _raw(), port, EXE))
    controller.firewallApplied.connect(lambda r: applied.append(r))
    r = controller.apply_firewall(True)
    assert r["ok"] is True
    assert _pump(qapp, lambda: applied)
    assert applied[0]["ok"] and applied[0]["mp"] is True
    assert _pump(qapp, lambda: controller.firewall.get("ok") is True)


def test_apply_not_twice_at_once(controller, monkeypatch, qapp):
    import threading

    gate = threading.Event()
    monkeypatch.setattr(fw, "apply_rules", lambda *a, **k: (gate.wait(3), {"ok": True})[1])
    monkeypatch.setattr(fw, "check_status", lambda port, ip="": fw.evaluate(_raw(), port, EXE))
    assert controller.apply_firewall(False)["ok"] is True
    assert controller.apply_firewall(False)["ok"] is False      # ya en curso
    gate.set()
    assert _pump(qapp, lambda: not controller.firewall["busy"])
