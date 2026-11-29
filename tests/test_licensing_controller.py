"""Pruebas del controlador de licencia (puente QML): login y Ctrl+M."""
from __future__ import annotations

import pytest

from app.bridge.controllers import LicensingController
from app.context import init_context
from app.core.licensing import LicenseStore, LicensingService


@pytest.fixture()
def ctx(db, bus, settings, tmp_path):
    from app.core.backup import BackupManager
    from app.core.security import SecurityManager

    init_context(
        settings=settings,
        db=db,
        bus=bus,
        security=SecurityManager(tmp_path / "security.key"),
        backup=BackupManager(
            db_path=lambda: tmp_path / "test.db",
            backup_dir=lambda: tmp_path / "backups",
            keep=3,
        ),
        printer=None,
        catalog=None,
        inventory=None,
        shopping=None,
        alerts=None,
        sales=None,
        stats=None,
        licensing=LicensingService(LicenseStore(tmp_path / "license.json")),
    )
    from app.context import ctx as app_ctx

    return app_ctx


class TestLicensingController:
    def test_login_ok_emits_signal(self, ctx):
        ctrl = LicensingController(ctx)
        signals: list[bool] = []
        ctrl.loginAccepted.connect(lambda: signals.append(True))
        result = ctrl.login("nato", "1208")
        assert result["ok"] is True
        assert signals == [True]
        assert ctrl.isMaster is True
        assert ctrl.logged is True
        assert ctrl.sessionUser == "nato"

    def test_login_fail_no_signal(self, ctx):
        ctrl = LicensingController(ctx)
        signals: list[bool] = []
        ctrl.loginAccepted.connect(lambda: signals.append(True))
        result = ctrl.login("nato", "0000")
        assert result["ok"] is False
        assert "incorrectos" in result["message"]
        assert signals == []
        assert ctrl.logged is False

    def test_license_info_has_hwid(self, ctx):
        ctrl = LicensingController(ctx)
        info = ctrl.license_info()
        assert info["ok"] is True
        assert len(info["hwid"]) == 8
        assert info["username"] == "nato"

    def test_set_business_credentials_flow(self, ctx):
        ctrl = LicensingController(ctx)
        # Sin sesión maestra → rechaza
        denied = ctrl.set_business_credentials("cafe", "clave123", "clave123")
        assert denied["ok"] is False
        # Con sesión maestra → guarda
        ctx.licensing.verify_login("nato", "1208")
        ok = ctrl.set_business_credentials("cafe", "clave123", "clave123")
        assert ok["ok"] is True
        assert ctx.licensing.verify_login("cafe", "clave123")["ok"] is True
