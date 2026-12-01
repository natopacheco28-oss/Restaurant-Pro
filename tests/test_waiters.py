"""Pruebas de meseros: alta con PIN, identificación en comandas (APK) y
selector al cobrar. El ticket imprime el mesero que atendió."""
from __future__ import annotations

import json
import socket

import pytest

from app.signals import SignalBus
from app.core.services.waiter_service import WaiterError, WaiterService


@pytest.fixture()
def waiters(db, bus):
    return WaiterService(db, bus)


class TestWaiterService:
    def test_add_and_list(self, waiters):
        w = waiters.add_waiter("Ana López", "1234")
        assert w["name"] == "Ana López"
        assert w["has_pin"] is True
        rows = waiters.list_waiters()
        assert [r["name"] for r in rows] == ["Ana López"]
        # el hash del PIN nunca sale en las filas
        assert "pin_hash" not in rows[0] and "pin_salt" not in rows[0]

    def test_add_without_pin(self, waiters):
        w = waiters.add_waiter("Beto")
        assert w["has_pin"] is False

    def test_duplicate_name_rejected(self, waiters):
        waiters.add_waiter("Ana López")
        with pytest.raises(WaiterError):
            waiters.add_waiter("ana lópez")

    def test_invalid_name_and_pin(self, waiters):
        with pytest.raises(WaiterError):
            waiters.add_waiter("A")
        waiters.add_waiter("Beto", "1234")
        with pytest.raises(WaiterError):
            waiters.set_pin(waiters.list_waiters()[0]["id"], "12")
        with pytest.raises(WaiterError):
            waiters.set_pin(waiters.list_waiters()[0]["id"], "abcd")
        with pytest.raises(WaiterError):
            waiters.set_pin(waiters.list_waiters()[0]["id"], "12345678")

    def test_verify_name_and_pin(self, waiters):
        waiters.add_waiter("Ana López", "9876")
        assert waiters.verify("Ana López", "9876") is not None
        assert waiters.verify("ana lópez", "9876") is not None
        assert waiters.verify("Ana López", "0000") is None
        assert waiters.verify("Ana López") is None  # tiene PIN y no lo envió
        assert waiters.verify("Nadie") is None

    def test_verify_without_pin(self, waiters):
        waiters.add_waiter("Beto")
        assert waiters.verify("Beto") is not None
        assert waiters.verify("Beto", "9999") is not None  # sin PIN ignora

    def test_inactive_waiter_not_verified(self, waiters):
        w = waiters.add_waiter("Ana López")
        waiters.set_waiter(w["id"], active=False)
        assert waiters.verify("Ana López") is None
        assert waiters.resolve_name(w["id"]) == ""
        assert [r["name"] for r in waiters.list_waiters(only_active=True)] == []

    def test_rename_and_resolve(self, waiters):
        w = waiters.add_waiter("Ana López")
        waiters.set_waiter(w["id"], name="Ana L. Pérez")
        assert waiters.resolve_name(w["id"]) == "Ana L. Pérez"


class TestComandaWithWaiter:
    @pytest.fixture()
    def comandas(self, db, bus):
        from app.core.services.comanda_service import ComandaService

        return ComandaService(db, bus)

    def test_comanda_stores_waiter_id(self, comandas, waiters):
        w = waiters.add_waiter("Ana López", "1234")
        created = comandas.create_comanda(
            [{"name": "Tacos", "qty": 2}], waiter_id=w["id"])
        assert created["waiter"] == "Ana López"
        assert created["waiter_id"] == w["id"]

    def test_comanda_invalid_waiter_falls_back(self, comandas):
        created = comandas.create_comanda(
            [{"name": "Agua", "qty": 1}], waiter="Texto libre", waiter_id=99)
        assert created["waiter"] == "Texto libre"
        assert created["waiter_id"] == 0


@pytest.fixture()
def comandas(db, bus):
    from app.core.services.comanda_service import ComandaService

    return ComandaService(db, bus)


@pytest.fixture()
def catalog_svc(db, bus):
    from app.core.services.catalog_service import CatalogService

    return CatalogService(db, bus)


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _rpc(port: int, payload: dict) -> dict:
    with socket.create_connection(("127.0.0.1", port), timeout=8) as sock:
        sock.sendall(
            (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
        buffer = b""
        while b"\n" not in buffer:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buffer += chunk
    return json.loads(buffer.decode("utf-8"))


@pytest.fixture()
def server(comandas, catalog_svc, bus, settings, waiters):
    from app.core.network.comanda_server import ComandaServer

    srv = ComandaServer(comandas, catalog_svc, bus, settings,
                        waiter_service=waiters)
    yield srv
    srv.stop()


class TestServerWaiters:
    def test_waiters_action_lists_active(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        waiters.add_waiter("Beto Ruiz")
        inactive = waiters.add_waiter("César Inactivo")
        waiters.set_waiter(inactive["id"], active=False)
        assert server.start() is True
        response = _rpc(server.port, {"action": "waiters"})
        assert response["ok"] is True
        names = [w["name"] for w in response["waiters"]]
        assert names == ["Ana López", "Beto Ruiz"]
        assert response["waiters"][0]["needs_pin"] is True
        assert response["waiters"][1]["needs_pin"] is False

    def test_register_device_with_waiter_pin(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        ok = _rpc(server.port, {
            "action": "register_device", "role": "mesero",
            "device_name": "APK-1", "waiter": "Ana López", "pin": "1234"})
        assert ok["ok"] is True and ok["waiter"] == "Ana López"
        bad = _rpc(server.port, {
            "action": "register_device", "role": "mesero",
            "waiter": "Ana López", "pin": "0000"})
        assert bad["ok"] is False and "PIN" in bad["message"]
        unknown = _rpc(server.port, {
            "action": "register_device", "role": "mesero",
            "waiter": "Fulano"})
        assert unknown["ok"] is False and "no registrado" in unknown["message"]

    def test_new_comanda_identifies_waiter_by_id(self, server, settings,
                                                 waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        ana = waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "new_comanda", "waiter_id": ana["id"],
            "table": "Mesa 1",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is True
        comanda = server._service.get_comanda(response["id"])
        assert comanda["waiter"] == "Ana López"
        assert comanda["waiter_id"] == ana["id"]

    def test_new_comanda_wrong_pin_rejected(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "new_comanda", "waiter": "Ana López", "pin": "0000",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is False and "PIN" in response["message"]

    def test_new_comanda_right_pin_canonicalizes(self, server, settings,
                                                 waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "new_comanda", "waiter": "ana lópez", "pin": "1234",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is True
        comanda = server._service.get_comanda(response["id"])
        assert comanda["waiter"] == "Ana López"  # nombre canónico

    def test_new_comanda_free_waiter_text_still_works(self, server, settings):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "new_comanda", "waiter": "Mesero libre",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is True
        comanda = server._service.get_comanda(response["id"])
        assert comanda["waiter"] == "Mesero libre"


class TestWaitersController:
    @pytest.fixture()
    def ctx(self, db, bus, tmp_path, waiters):
        from app.context import init_context
        from app.core.backup import BackupManager
        from app.core.security import SecurityManager

        init_context(
            settings=None, db=db, bus=bus,
            security=SecurityManager(tmp_path / "security.key"),
            backup=BackupManager(
                db_path=lambda: tmp_path / "test.db",
                backup_dir=lambda: tmp_path / "backups", keep=3),
            printer=None, catalog=None, inventory=None, shopping=None,
            alerts=None, sales=None, stats=None, waiters=waiters)
        from app.context import ctx as app_ctx

        return app_ctx

    def test_add_rename_toggle(self, ctx):
        from app.bridge.controllers import WaitersController

        ctrl = WaitersController(ctx)
        result = ctrl.add_waiter("Ana López", "1234")
        assert result["ok"] is True
        assert ctrl.waiters.rowCount() == 1
        wid = result["waiter"]["id"]
        renamed = ctrl.rename_waiter(wid, "Ana L. Pérez")
        assert renamed["ok"] is True
        off = ctrl.set_active(wid, False)
        assert off["ok"] is True
        assert ctrl.waiters.rows[0]["active"] == 0

    def test_pin_management(self, ctx):
        from app.bridge.controllers import WaitersController

        ctrl = WaitersController(ctx)
        wid = ctrl.add_waiter("Ana López")["waiter"]["id"]
        assert ctrl.waiters.rows[0]["has_pin"] is False
        result = ctrl.set_pin(wid, "4321")
        assert result["ok"] is True
        assert ctrl.waiters.rows[0]["has_pin"] is True

    def test_waiter_at(self, ctx):
        from app.bridge.controllers import WaitersController

        ctrl = WaitersController(ctx)
        ctrl.add_waiter("Ana López")
        first = ctrl.waiter_at(0)
        assert first["name"] == "Ana López"
        assert ctrl.waiter_at(5)["id"] == 0


class TestStaffRolesAndLogin:
    """v1.12.0: personal con rol (mesero/cocina) y login de la APK."""

    def test_add_with_role(self, waiters):
        cook = waiters.add_waiter("Chef Beto", "4321", role="cocina")
        assert cook["role"] == "cocina"
        assert cook["has_pin"] is True

    def test_add_invalid_role_rejected(self, waiters):
        from app.core.services.waiter_service import WaiterError

        with pytest.raises(WaiterError):
            waiters.add_waiter("Fantasma", role="gerente")

    def test_list_filter_by_role(self, waiters):
        waiters.add_waiter("Ana López")
        waiters.add_waiter("Chef Beto", role="cocina")
        meseros = waiters.list_waiters(role="mesero")
        cocina = waiters.list_waiters(role="cocina")
        assert [w["name"] for w in meseros] == ["Ana López"]
        assert [w["name"] for w in cocina] == ["Chef Beto"]

    def test_set_role(self, waiters):
        row = waiters.add_waiter("Dani Dupla")
        updated = waiters.set_waiter(row["id"], role="cocina")
        assert updated["role"] == "cocina"
        assert waiters.get_waiter(row["id"])["role"] == "cocina"

    def test_verify_role_mismatch(self, waiters):
        waiters.add_waiter("Ana López", "1234", role="mesero")
        assert waiters.verify("Ana López", "1234", role="mesero") is not None
        assert waiters.verify("Ana López", "1234", role="cocina") is None

    def test_login_ok(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "login", "role": "mesero",
            "user": "ana lopez", "pin": "1234"})
        assert response["ok"] is True
        assert response["user"]["name"] == "Ana López"
        assert response["user"]["role"] == "mesero"

    def test_login_wrong_pin(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "login", "role": "mesero",
            "user": "Ana López", "pin": "9999"})
        assert response["ok"] is False
        assert "PIN" in response["message"]

    def test_login_wrong_role_rejected(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        waiters.add_waiter("Chef Beto", "4321", role="cocina")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "login", "role": "mesero",
            "user": "Chef Beto", "pin": "4321"})
        assert response["ok"] is False
        assert "cocina" in response["message"]

    def test_login_unknown_user_rejected(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López")
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "login", "role": "mesero",
            "user": "Extraño", "pin": ""})
        assert response["ok"] is False
        assert "no registrado" in response["message"]

    def test_login_cocina_receives_orders(self, server, settings, waiters,
                                          comandas, catalog_svc):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López", "1234")
        waiters.add_waiter("Chef Beto", "4321", role="cocina")
        assert server.start() is True
        cook = _rpc(server.port, {
            "action": "login", "role": "cocina",
            "user": "Chef Beto", "pin": "4321"})
        assert cook["ok"] is True
        assert cook["user"]["role"] == "cocina"
        sent = _rpc(server.port, {
            "action": "new_comanda", "waiter_id": 1, "table": "Mesa 2",
            "items": [{"name": "Agua", "qty": 1, "note": ""}]})
        assert sent["ok"] is True
        orders = _rpc(server.port, {"action": "comandas"})
        assert orders["ok"] is True
        assert any(c["folio"] == sent["folio"] for c in orders["comandas"])

    def test_login_free_mode_without_staff(self, server, settings):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        assert server.start() is True
        response = _rpc(server.port, {
            "action": "login", "role": "mesero", "user": "Nadie", "pin": ""})
        assert response["ok"] is True
        assert response.get("free_mode") is True

    def test_waiters_action_role_filter(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": _free_port()})
        waiters.add_waiter("Ana López")
        waiters.add_waiter("Chef Beto", role="cocina")
        assert server.start() is True
        response = _rpc(server.port,
                             {"action": "waiters", "role": "cocina"})
        assert response["ok"] is True
        assert [w["name"] for w in response["waiters"]] == ["Chef Beto"]
        assert response["waiters"][0]["role"] == "cocina"

    def test_lan_ips(self):
        from app.core.network.comanda_server import lan_ips

        from app.core.network.comanda_server import is_lan_candidate

        ips = lan_ips()      # solo IP reales (puede estar vacía sin red)
        assert isinstance(ips, list)
        assert all(is_lan_candidate(ip) for ip in ips)


class TestStaffDelete:
    """v1.13.0: eliminación PERMANENTE de personal desde la PC."""

    @pytest.fixture()
    def ctx(self, db, bus, tmp_path, waiters):
        from app.context import init_context
        from app.core.backup import BackupManager
        from app.core.security import SecurityManager

        init_context(
            settings=None, db=db, bus=bus,
            security=SecurityManager(tmp_path / "security.key"),
            backup=BackupManager(
                db_path=lambda: tmp_path / "test.db",
                backup_dir=lambda: tmp_path / "backups", keep=3),
            printer=None, catalog=None, inventory=None, shopping=None,
            alerts=None, sales=None, stats=None, waiters=waiters)
        from app.context import ctx as app_ctx

        return app_ctx

    def test_delete_removes_row(self, waiters):
        row = waiters.add_waiter("Ana López", "1234")
        removed = waiters.delete_waiter(row["id"])
        assert removed["name"] == "Ana López"
        assert waiters.list_waiters() == []
        assert waiters.list_waiters(only_active=True) == []

    def test_delete_unknown_raises(self, waiters):
        from app.core.services.waiter_service import WaiterError

        with pytest.raises(WaiterError):
            waiters.delete_waiter(999)

    def test_delete_cocina_role(self, waiters):
        row = waiters.add_waiter("Chef Beto", "4321", role="cocina")
        waiters.delete_waiter(row["id"])
        assert waiters.list_waiters(role="cocina") == []

    def test_deleted_user_cannot_login(self, waiters):
        row = waiters.add_waiter("Ana López", "1234")
        waiters.delete_waiter(row["id"])
        assert waiters.verify("Ana López", "1234") is None

    def test_delete_mesero_borra_solo_lo_que_creo(self, db, waiters):
        """Al eliminar a un mesero se borran SOLO las comandas que CREÓ
        (created_by_id). Las de otros, las creadas en la PC aunque lo
        nombren y las antiguas sin propietario se conservan."""
        from app.core.services.comanda_service import ComandaService

        comandas = ComandaService(db, SignalBus())
        ana = waiters.add_waiter("Ana López")
        beto = waiters.add_waiter("Beto Ruiz")
        own1 = comandas.create_comanda(
            items=[{"name": "Agua", "qty": 1}], waiter=ana["name"],
            waiter_id=ana["id"], created_by_id=ana["id"],
            created_by_role="mesero")
        comandas.create_comanda(
            items=[{"name": "Taco", "qty": 2}], waiter=ana["name"],
            waiter_id=ana["id"], created_by_id=ana["id"],
            created_by_role="mesero")
        # PC: comanda manual asignada a Ana → NO es suya
        pc = comandas.create_comanda(items=[{"name": "Café", "qty": 1}],
                                     waiter=ana["name"], waiter_id=ana["id"],
                                     device="PC")
        # Antigua, solo con su nombre → propietario no determinable
        legacy = comandas.create_comanda(items=[{"name": "Pan", "qty": 1}],
                                         waiter="ana lopez")
        other = comandas.create_comanda(
            items=[{"name": "Sopa", "qty": 1}], waiter=beto["name"],
            waiter_id=beto["id"], created_by_id=beto["id"],
            created_by_role="mesero")
        assert waiters.history_count(ana["id"]) == 2
        removed = waiters.delete_waiter(ana["id"])
        assert removed["history_deleted"] == 2
        left = sorted(r["id"] for r in comandas.list_comandas())
        assert left == sorted([pc["id"], legacy["id"], other["id"]])
        with pytest.raises(Exception):
            comandas.get_comanda(own1["id"])
        kept = comandas.get_comanda(pc["id"])
        assert kept["waiter"] == "Ana López" and kept["waiter_id"] == 0
        assert db.one("SELECT * FROM waiters WHERE id = ?", (ana["id"],)) \
            is None

    def test_delete_cocina_no_borra_lo_que_solo_atendio(self, db, waiters):
        """Cambiar el estado NO hace a cocina propietaria: al eliminarla se
        conservan las comandas que atendió (solo se limpia la referencia)."""
        from app.core.services.comanda_service import ComandaService

        comandas = ComandaService(db, SignalBus())
        chef = waiters.add_waiter("Chef Beto", "4321", role="cocina")
        a = comandas.create_comanda(items=[{"name": "Agua", "qty": 1}])
        updated = comandas.set_status(a["id"], "en_preparacion",
                                      kitchen_id=chef["id"])
        assert updated["kitchen_user"] == "Chef Beto"
        assert updated["kitchen_id"] == chef["id"]
        assert updated["created_by_id"] == 0
        removed = waiters.delete_waiter(chef["id"])
        assert removed["history_deleted"] == 0
        kept = comandas.get_comanda(a["id"])
        assert kept["kitchen_id"] == 0 and kept["kitchen_user"] == "Chef Beto"

    def test_ids_no_se_reutilizan(self, waiters):
        first = waiters.add_waiter("Ana López")
        waiters.delete_waiter(first["id"])
        again = waiters.add_waiter("Ana López")
        assert again["id"] > first["id"]

    def test_delete_sin_historial(self, waiters):
        row = waiters.add_waiter("Nuevo")
        assert waiters.history_count(row["id"]) == 0
        assert waiters.delete_waiter(row["id"])["history_deleted"] == 0

    def test_delete_no_toca_ventas(self, db, waiters):
        """Las ventas cobradas (registro contable) no se borran."""
        row = waiters.add_waiter("Ana López")
        db.execute("INSERT INTO cash_sessions (status) VALUES ('abierta')")
        db.execute(
            "INSERT INTO sales (folio, order_type, payment_method, subtotal, "
            "total, paid, change, cash_session_id, waiter) VALUES "
            "(1, 'mesa', 'efectivo', 20, 20, 20, 0, 1, 'Ana López')")
        waiters.delete_waiter(row["id"])
        assert db.one("SELECT COUNT(*) n FROM sales")["n"] == 1

    def test_name_reusable_after_delete(self, waiters):
        row = waiters.add_waiter("Ana López")
        waiters.delete_waiter(row["id"])
        again = waiters.add_waiter("Ana López", "1234")
        assert again["name"] == "Ana López"

    def test_controller_delete_waiter(self, ctx):
        from app.bridge.controllers import WaitersController

        ctrl = WaitersController(ctx)
        r1 = ctrl.add_waiter("Temporal", "1111")
        assert r1["ok"] is True
        assert ctrl.history_count(r1["waiter"]["id"]) == 0
        r2 = ctrl.delete_waiter(r1["waiter"]["id"])
        assert r2["ok"] is True and "eliminado" in r2["message"]
        assert r2["history_deleted"] == 0
        assert len(ctrl.waiters.rows) == 0
