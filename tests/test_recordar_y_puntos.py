"""«Recordar usuario y clave» en el inicio de sesión y valor del punto de
fidelidad configurable (Ajustes → Seguridad)."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.licensing import MASTER_USER, LicenseStore, LicensingService
from app.core.services.customer_service import (
    CustomerService,
    loyalty_point_value,
    validate_loyalty_rules,
)
from app.printing.ticket_builder import build_ticket_text

HWID = "hwid-de-prueba-0001"


# ----------------------------------------------------------------------
# Recordar usuario y clave (servicio de licencia)
# ----------------------------------------------------------------------

@pytest.fixture()
def lic_file(tmp_path) -> Path:
    return tmp_path / "license.json"


def _service(lic_file, hwid=HWID) -> LicensingService:
    return LicensingService(LicenseStore(lic_file), hwid=hwid)


def _with_business(lic_file, user="caja", password="clave123") -> LicensingService:
    svc = _service(lic_file)
    assert svc.verify_login(MASTER_USER, "1208")["ok"]
    assert svc.set_business_credentials(user, password, password)["ok"]
    svc.close_session()
    return svc


class TestRememberService:
    def test_remember_and_reopen_program(self, lic_file):
        svc = _with_business(lic_file)
        assert svc.verify_login("caja", "clave123")["ok"]
        assert svc.remember_session()["remembered"] is True
        # nuevo arranque del programa (misma PC)
        again = _service(lic_file)
        assert again.remembered_user() == "caja"
        r = again.login_remembered()
        assert r["ok"] is True and r["is_master"] is False
        assert again.session_user == "caja" and again.session_is_master is False

    def test_password_is_never_saved(self, lic_file):
        svc = _with_business(lic_file, password="MiClaveSecreta9")
        svc.verify_login("caja", "MiClaveSecreta9")
        svc.remember_session()
        raw = lic_file.read_text(encoding="utf-8")
        assert "MiClaveSecreta9" not in raw
        rec = json.loads(raw)["remember"]
        assert set(rec) == {"username", "token", "sig", "saved_at"}

    def test_password_change_forgets(self, lic_file):
        svc = _with_business(lic_file)
        svc.verify_login("caja", "clave123")
        svc.remember_session()
        svc.verify_login(MASTER_USER, "1208")
        svc.set_business_credentials("caja", "otraClave1", "otraClave1")
        assert _service(lic_file).remembered_user() == ""

    def test_tampered_hash_invalidates(self, lic_file):
        svc = _with_business(lic_file)
        svc.verify_login("caja", "clave123")
        svc.remember_session()
        data = json.loads(lic_file.read_text(encoding="utf-8"))
        data["pass_hash"] = data["pass_hash"][:-4] + "AAAA"     # otra clave
        lic_file.write_text(json.dumps(data), encoding="utf-8")
        again = _service(lic_file)
        assert again.remembered_user() == ""
        assert again.login_remembered()["ok"] is False
        assert "remember" not in json.loads(lic_file.read_text(encoding="utf-8"))

    def test_forged_signature_rejected(self, lic_file):
        svc = _with_business(lic_file)
        svc.verify_login("caja", "clave123")
        svc.remember_session()
        data = json.loads(lic_file.read_text(encoding="utf-8"))
        data["remember"]["sig"] = "0" * 64
        lic_file.write_text(json.dumps(data), encoding="utf-8")
        assert _service(lic_file).remembered_user() == ""

    def test_copied_to_other_pc_forgets(self, lic_file):
        svc = _with_business(lic_file)
        svc.verify_login("caja", "clave123")
        svc.remember_session()
        other = _service(lic_file, hwid="otra-pc-9999")
        assert other.remembered_user() == ""
        assert other.store.username() == MASTER_USER

    def test_master_is_never_remembered(self, lic_file):
        svc = _service(lic_file)              # licencia de fábrica (nato)
        assert svc.verify_login(MASTER_USER, "1208")["ok"]
        r = svc.remember_session()
        assert r["remembered"] is False and "maestro" in r["message"]
        assert _service(lic_file).remembered_user() == ""
        # tampoco con credenciales del negocio ya puestas
        biz = _with_business(lic_file)
        biz.verify_login(MASTER_USER, "1208")
        assert biz.remember_session()["remembered"] is False

    def test_forget(self, lic_file):
        svc = _with_business(lic_file)
        svc.verify_login("caja", "clave123")
        svc.remember_session()
        svc.forget_session()
        assert _service(lic_file).remembered_user() == ""

    def test_remember_needs_open_session(self, lic_file):
        svc = _with_business(lic_file)
        assert svc.remember_session()["remembered"] is False


# ----------------------------------------------------------------------
# Controlador QML (License.*)
# ----------------------------------------------------------------------

@pytest.fixture()
def lic_ctrl(lic_file):
    from app.bridge.controllers import LicensingController

    _with_business(lic_file)

    def make():
        ctx = SimpleNamespace(licensing=_service(lic_file))
        ctrl = LicensingController(ctx)
        accepted: list[bool] = []
        ctrl.loginAccepted.connect(lambda: accepted.append(True))
        return ctrl, accepted
    return make


class TestRememberController:
    def test_login_with_remember_then_one_click(self, lic_ctrl):
        ctrl, _ = lic_ctrl()
        assert ctrl.remembered()["active"] is False
        r = ctrl.login_with("caja", "clave123", True)
        assert r["ok"] and r["remembered"] is True and r["remember_notice"] == ""
        ctrl2, accepted = lic_ctrl()                      # se vuelve a abrir
        rem = ctrl2.remembered()
        assert rem["active"] is True and rem["username"] == "caja"
        r2 = ctrl2.login_remembered(True)
        assert r2["ok"] and ctrl2.logged and accepted == [True]
        assert ctrl2.sessionUser == "caja" and ctrl2.isMaster is False

    def test_unchecking_forgets_but_still_enters(self, lic_ctrl):
        ctrl, _ = lic_ctrl()
        ctrl.login_with("caja", "clave123", True)
        ctrl2, accepted = lic_ctrl()
        r = ctrl2.login_remembered(False)
        assert r["ok"] and accepted == [True]
        ctrl3, _ = lic_ctrl()
        assert ctrl3.remembered()["active"] is False

    def test_login_without_checkbox_forgets_previous(self, lic_ctrl):
        ctrl, _ = lic_ctrl()
        ctrl.login_with("caja", "clave123", True)
        ctrl.login_with("caja", "clave123", False)
        assert lic_ctrl()[0].remembered()["active"] is False

    def test_wrong_password_never_remembers(self, lic_ctrl):
        ctrl, accepted = lic_ctrl()
        r = ctrl.login_with("caja", "mala", True)
        assert r["ok"] is False and r["remembered"] is False and accepted == []
        assert lic_ctrl()[0].remembered()["active"] is False

    def test_master_enters_with_notice(self, lic_ctrl):
        ctrl, accepted = lic_ctrl()
        r = ctrl.login_with(MASTER_USER, "1208", True)
        assert r["ok"] and accepted == [True]
        assert r["remembered"] is False and "maestro" in r["remember_notice"]

    def test_stale_remember_fails_cleanly(self, lic_ctrl):
        ctrl, accepted = lic_ctrl()
        r = ctrl.login_remembered(True)                  # nada recordado
        assert r["ok"] is False and accepted == [] and "Escribe" in r["message"]

    def test_old_login_slot_unchanged(self, lic_ctrl):
        ctrl, accepted = lic_ctrl()
        assert ctrl.login("caja", "clave123")["ok"] and accepted == [True]


# ----------------------------------------------------------------------
# Ventana de inicio de sesión (QML real con un License simulado)
# ----------------------------------------------------------------------

class TestLoginWindowQml:
    def _load(self, remembered_user=""):
        from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
        from PySide6.QtQml import QQmlApplicationEngine

        class FakeLicense(QObject):
            loggedChanged = Signal()

            def __init__(self):
                super().__init__()
                self.calls: list = []
                self._logged = False

            def _get_logged(self):
                return self._logged

            logged = Property(bool, _get_logged, notify=loggedChanged)

            @Slot(result="QVariantMap")
            def license_info(self):
                return {"ok": True, "hwid": "ABCD1234"}

            @Slot(result="QVariantMap")
            def remembered(self):
                return {"ok": True, "username": remembered_user,
                        "active": bool(remembered_user)}

            @Slot(str, str, bool, result="QVariantMap")
            def login_with(self, user, password, remember):
                self.calls.append(("login_with", user, password, remember))
                return {"ok": False, "message": "Usuario o clave incorrectos."}

            @Slot(bool, result="QVariantMap")
            def login_remembered(self, remember):
                self.calls.append(("login_remembered", remember))
                return {"ok": False, "message": "El usuario recordado ya no es válido."}

            @Slot()
            def forget_remembered(self):
                self.calls.append(("forget",))

        class FakeBridge(QObject):
            def _logo(self):
                return ""

            logoUrl = Property(str, _logo, constant=True)

        class FakeTheme(QObject):
            def _c(self):
                return "#64748B"

            textSec = Property(str, _c, constant=True)

        root_dir = Path(__file__).resolve().parents[1] / "app" / "qml"
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(root_dir))
        lic, bridge, theme = FakeLicense(), FakeBridge(), FakeTheme()
        engine.rootContext().setContextProperty("License", lic)
        engine.rootContext().setContextProperty("Bridge", bridge)
        engine.rootContext().setContextProperty("T", theme)
        engine.load(QUrl.fromLocalFile(str(root_dir / "pages" / "LicenseLogin.qml")))
        assert engine.rootObjects(), "LicenseLogin.qml no cargó"
        win = engine.rootObjects()[0]
        self._keep = (engine, lic, bridge, theme)
        return win, lic

    @staticmethod
    def _find(win, name):
        from PySide6.QtCore import QObject

        return win.findChild(QObject, name)

    def test_checkbox_appears_after_typing_user_and_password(self):
        from PySide6.QtCore import QMetaObject, Qt

        win, lic = self._load()
        row, box = self._find(win, "rememberRow"), self._find(win, "rememberBox")
        user, pw = self._find(win, "userInput"), self._find(win, "passInput")
        assert row.property("visible") is False
        user.setProperty("text", "caja")
        assert row.property("visible") is False
        pw.setProperty("text", "clave123")
        assert row.property("visible") is True
        assert box.property("checked") is False
        box.setProperty("checked", True)
        QMetaObject.invokeMethod(win, "_try", Qt.DirectConnection)
        assert lic.calls[-1] == ("login_with", "caja", "clave123", True)
        win.close()

    def test_remembered_user_prefilled_one_click(self):
        from PySide6.QtCore import QMetaObject, Qt

        win, lic = self._load(remembered_user="caja")
        assert self._find(win, "userInput").property("text") == "caja"
        assert self._find(win, "passInput").property("text") == ""
        assert self._find(win, "rememberRow").property("visible") is True
        assert self._find(win, "rememberBox").property("checked") is True
        assert win.property("rememberedMode") is True
        QMetaObject.invokeMethod(win, "_try", Qt.DirectConnection)
        assert lic.calls[-1] == ("login_remembered", True)
        # el recuerdo ya no vale → vuelve a pedir la clave
        assert win.property("rememberedMode") is False
        assert "ya no es válido" in self._find(win, "errorLabel").property("text")
        win.close()


# ----------------------------------------------------------------------
# Valor del punto de fidelidad
# ----------------------------------------------------------------------

@pytest.fixture()
def customers(db, bus, settings):
    return CustomerService(db, bus, settings)


class TestPointValueRules:
    @pytest.mark.parametrize("rate,value,expected", [
        ("100", "1", (100.0, 1.0)),
        ("50", "0.50", (50.0, 0.5)),
        ("$200", "2,5", (200.0, 2.5)),
        (" 10 ", "$0.10", (10.0, 0.1)),
    ])
    def test_valid(self, rate, value, expected):
        assert validate_loyalty_rules(rate, value) == expected

    @pytest.mark.parametrize("rate,value,msg", [
        ("0", "1", "mayores a 0"),
        ("-5", "1", "mayores a 0"),
        ("abc", "1", "pesos de compra"),
        ("", "1", "pesos de compra"),
        ("100", "0", "mayor a $0"),
        ("100", "", "vale 1 punto"),
        ("100", "nan", "mayor a $0"),
    ])
    def test_invalid(self, rate, value, msg):
        with pytest.raises(ValueError, match=msg.replace("$", r"\$")):
            validate_loyalty_rules(rate, value)

    def test_default_and_bad_setting(self, settings):
        assert loyalty_point_value(settings) == 1.0
        settings.set("loyalty.point_value", "basura")
        assert loyalty_point_value(settings) == 1.0
        settings.set("loyalty.point_value", -3)
        assert loyalty_point_value(settings) == 1.0
        settings.set("loyalty.point_value", 0.25)
        assert loyalty_point_value(settings) == 0.25


class TestPointValueControllers:
    def test_settings_controller_saves_both(self, settings, bus, customers):
        from app.bridge.controllers import SettingsController

        ctx = SimpleNamespace(settings=settings, bus=bus,
                              backup=SimpleNamespace(list_backups=lambda: []))
        ctrl = SettingsController(ctx)
        changed: list[bool] = []
        ctrl.settingsChanged.connect(lambda: changed.append(True))
        r = ctrl.set_loyalty_rules("50", "0.5")
        assert r["ok"] and changed
        assert ctrl.loyaltyPointValue == 0.5 and ctrl.loyaltyPesosPerPoint == 50.0
        assert settings.get("loyalty.point_value") == 0.5
        assert settings.get("loyalty.pesos_per_point") == 50.0
        # la acumulación usa la nueva regla
        settings.set("loyalty.enabled", True)
        assert customers.points_for_total(250) == 5
        assert customers.point_value == 0.5 and customers.points_money(5) == 2.5

    def test_settings_controller_rejects_invalid(self, settings, bus):
        from app.bridge.controllers import SettingsController

        ctx = SimpleNamespace(settings=settings, bus=bus,
                              backup=SimpleNamespace(list_backups=lambda: []))
        ctrl = SettingsController(ctx)
        r = ctrl.set_loyalty_rules("100", "0")
        assert r["ok"] is False and "mayor a $0" in r["message"]
        assert loyalty_point_value(settings) == 1.0          # sin cambios

    def test_customers_controller_money(self, settings, bus, db, customers):
        from app.bridge.controllers import CustomersController

        settings.set("loyalty.point_value", 0.5)
        ctx = SimpleNamespace(settings=settings, bus=bus, customers=customers, db=db)
        ctrl = CustomersController(ctx)
        assert ctrl.pointValue == 0.5
        assert ctrl.points_money(10) == "$5.00"
        assert ctrl.points_money(1) == "$0.50"


class TestTicketShowsPointsValue:
    def _sale(self, **extra):
        sale = {"folio": 7, "datetime": "2026-11-30 13:00:00", "order_type": "mesa",
                "payment_method": "efectivo", "subtotal": 480, "discount": 0, "tax": 0,
                "tip": 0, "total": 480, "paid": 500, "change": 20,
                "customer": "Ana López", "points_earned": 4, "points_balance": 10}
        sale.update(extra)
        return sale

    def test_value_line_uses_point_value(self, settings):
        settings.update({"loyalty.enabled": True, "loyalty.point_value": 0.5})
        items = [{"product_name": "Comida", "quantity": 1, "unit_price": 480}]
        for width in (32, 48):
            text = build_ticket_text(self._sale(), items, settings, width=width)
            assert "Balance de puntos" in text
            line = next(ln for ln in text.splitlines() if "Valor de sus puntos" in ln)
            assert line.rstrip().endswith("$5.00") and len(line) <= width

    def test_no_value_line_when_disabled(self, settings):
        settings.update({"loyalty.enabled": False})
        items = [{"product_name": "Comida", "quantity": 1, "unit_price": 480}]
        assert "Valor de sus puntos" not in build_ticket_text(self._sale(), items, settings)
