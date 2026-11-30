"""Firewall de Windows: reglas para la APK (TCP del servidor + UDP 5353).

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
         bcast=True, profile="Any"):
    rules = {}
    common = {"program": program, "enabled": "True", "action": "Allow",
              "profile": profile, "remote": "LocalSubnet,10.0.0.0/8"}
    if tcp:
        rules[fw.tcp_rule_name(port)] = dict(common, port=str(port))
    if mdns:
        rules[fw.RULE_MDNS] = dict(common, port="5353")
    if bcast:
        rules[fw.RULE_BROADCAST] = dict(common, port="5510")
    return {"rules": rules, "blocks": blocks, "category": category}


class TestEvaluate:
    def test_all_good(self):
        st = fw.evaluate(_raw(), 5510, EXE)
        assert st["ok"] is True and st["tcp"] and st["mdns"]
        assert "listo" in st["message"]

    def test_missing_rules(self):
        st = fw.evaluate(_raw(tcp=False, mdns=False), 5510, EXE)
        assert st["ok"] is False
        assert "TCP 5510" in st["message"] and "UDP 5353" in st["message"]

    def test_port_changed_means_missing(self):
        st = fw.evaluate(_raw(port=5510), 6000, EXE)
        assert st["tcp"] is False and st["ok"] is False

    def test_rule_for_other_program_does_not_count(self):
        # carpeta portable movida: la regla apunta al .exe viejo
        st = fw.evaluate(_raw(program=r"D:\viejo\RestaurantePro.exe"), 5510, EXE)
        assert st["tcp"] is False and st["mdns"] is False

    def test_path_case_insensitive_on_windows_style(self, monkeypatch):
        monkeypatch.setattr(fw.os.path, "normcase", lambda p: p.lower())
        st = fw.evaluate(_raw(program=EXE.upper()), 5510, EXE)
        assert st["ok"] is True

    def test_disabled_or_block_rule(self):
        raw = _raw()
        raw["rules"][fw.RULE_MDNS]["enabled"] = "False"
        assert fw.evaluate(raw, 5510, EXE)["mdns"] is False
        raw = _raw()
        raw["rules"][fw.tcp_rule_name(5510)]["action"] = "Block"
        assert fw.evaluate(raw, 5510, EXE)["tcp"] is False

    def test_windows_block_rules_reported(self):
        st = fw.evaluate(_raw(blocks=2), 5510, EXE)
        assert st["ok"] is False and st["blocks"] == 2
        assert "BLOQUEAN" in st["message"]

    def test_public_network_is_not_a_problem_anymore(self):
        # Ethernet nueva = «Pública» en Windows: las reglas valen igual
        st = fw.evaluate(_raw(category="Public"), 5510, EXE)
        assert st["ok"] is True and st["public"] is True

    def test_old_private_only_rules_are_offered_again(self):
        st = fw.evaluate(_raw(profile="Domain, Private"), 5510, EXE)
        assert st["ok"] is False and st["tcp"] is False and st["mdns"] is False

    def test_profile_including_public_is_ok(self):
        assert fw.evaluate(_raw(profile="Domain, Private, Public"), 5510, EXE)["ok"]

    def test_missing_broadcast_rule(self):
        st = fw.evaluate(_raw(bcast=False), 5510, EXE)
        assert st["ok"] is False and st["broadcast"] is False
        assert "UDP 5510" in st["message"]

    def test_broadcast_rule_is_fixed_port_even_if_tcp_changes(self):
        st = fw.evaluate(_raw(port=6000), 6000, EXE)
        assert st["ok"] is True and st["broadcast"] is True


class TestScripts:
    def test_apply_script_contents(self):
        script = fw.apply_script(5599, EXE, r"C:\Temp\r.txt", ip="192.168.1.20")
        assert "-Protocol TCP -LocalPort 5599" in script
        assert "-Protocol UDP -LocalPort 5353" in script
        assert "-Direction Inbound -Action Allow" in script
        assert "-Protocol UDP -LocalPort 5510" in script
        # cualquier perfil (Ethernet «Pública»), pero solo desde la red local
        assert script.count("-Profile Any -RemoteAddress $remote") == 3
        assert "$remote = @('LocalSubnet', '10.0.0.0/8', '172.16.0.0/12', " \
               "'192.168.0.0/16')" in script
        assert "-RemoteAddress Any" not in script
        assert f"$exe = '{EXE}'" in script
        # solo borra/reemplaza reglas de SU grupo
        assert "Get-NetFirewallRule -Group 'Restaurant Pro'" in script
        assert "Remove-NetFirewallRule" in script
        # bloqueos de Windows: se desactivan, nunca se borran
        assert "Disable-NetFirewallRule" in script
        assert script.count("Remove-NetFirewallRule") == 1
        # sin «marcar red privada» si no se pidió
        assert "Set-NetConnectionProfile" not in script

    def test_make_private_only_when_requested(self):
        script = fw.apply_script(5510, EXE, "r.txt", ip="192.168.1.20", make_private=True)
        assert "Set-NetConnectionProfile" in script
        assert "'192.168.1.20'" in script
        assert "-eq 'Public'" in script

    def test_quotes_are_escaped(self):
        weird = r"C:\Bob's Café\RestaurantePro.exe"
        script = fw.apply_script(5510, weird, "r.txt")
        assert "'C:\\Bob''s Café\\RestaurantePro.exe'" in script

    def test_status_script_is_read_only(self):
        script = fw.status_script(5510, "192.168.1.20")
        for verb in ("New-NetFirewallRule", "Remove-NetFirewallRule",
                     "Disable-NetFirewallRule", "Set-NetConnectionProfile"):
            assert verb not in script
        assert "ConvertTo-Json" in script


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
    monkeypatch.setattr(fw, "apply_rules", lambda port, ip="", make_private=False: {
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
