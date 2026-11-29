"""Pruebas de meseros: alta con PIN, identificación en comandas (APK) y
selector al cobrar. El ticket imprime el mesero que atendió."""
from __future__ import annotations

import json
import socket

import pytest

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


class TestServerWaiters:
    @pytest.fixture()
    def comandas(self, db, bus):
        from app.core.services.comanda_service import ComandaService

        return ComandaService(db, bus)

    @pytest.fixture()
    def catalog_svc(self, db, bus):
        from app.core.services.catalog_service import CatalogService

        return CatalogService(db, bus)

    @staticmethod
    def _free_port() -> int:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        return port

    def _rpc(self, port: int, payload: dict) -> dict:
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
    def server(self, comandas, catalog_svc, bus, settings, waiters):
        from app.core.network.comanda_server import ComandaServer

        srv = ComandaServer(comandas, catalog_svc, bus, settings,
                            waiter_service=waiters)
        yield srv
        srv.stop()

    def test_waiters_action_lists_active(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        waiters.add_waiter("Ana López", "1234")
        waiters.add_waiter("Beto Ruiz")
        inactive = waiters.add_waiter("César Inactivo")
        waiters.set_waiter(inactive["id"], active=False)
        assert server.start() is True
        response = self._rpc(server.port, {"action": "waiters"})
        assert response["ok"] is True
        names = [w["name"] for w in response["waiters"]]
        assert names == ["Ana López", "Beto Ruiz"]
        assert response["waiters"][0]["needs_pin"] is True
        assert response["waiters"][1]["needs_pin"] is False

    def test_register_device_with_waiter_pin(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        ok = self._rpc(server.port, {
            "action": "register_device", "role": "mesero",
            "device_name": "APK-1", "waiter": "Ana López", "pin": "1234"})
        assert ok["ok"] is True and ok["waiter"] == "Ana López"
        bad = self._rpc(server.port, {
            "action": "register_device", "role": "mesero",
            "waiter": "Ana López", "pin": "0000"})
        assert bad["ok"] is False and "PIN" in bad["message"]
        unknown = self._rpc(server.port, {
            "action": "register_device", "role": "mesero",
            "waiter": "Fulano"})
        assert unknown["ok"] is False and "no registrado" in unknown["message"]

    def test_new_comanda_identifies_waiter_by_id(self, server, settings,
                                                 waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        ana = waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = self._rpc(server.port, {
            "action": "new_comanda", "waiter_id": ana["id"],
            "table": "Mesa 1",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is True
        comanda = server._service.get_comanda(response["id"])
        assert comanda["waiter"] == "Ana López"
        assert comanda["waiter_id"] == ana["id"]

    def test_new_comanda_wrong_pin_rejected(self, server, settings, waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = self._rpc(server.port, {
            "action": "new_comanda", "waiter": "Ana López", "pin": "0000",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is False and "PIN" in response["message"]

    def test_new_comanda_right_pin_canonicalizes(self, server, settings,
                                                 waiters):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        waiters.add_waiter("Ana López", "1234")
        assert server.start() is True
        response = self._rpc(server.port, {
            "action": "new_comanda", "waiter": "ana lópez", "pin": "1234",
            "items": [{"name": "Agua", "qty": 1}]})
        assert response["ok"] is True
        comanda = server._service.get_comanda(response["id"])
        assert comanda["waiter"] == "Ana López"  # nombre canónico

    def test_new_comanda_free_waiter_text_still_works(self, server, settings):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        assert server.start() is True
        response = self._rpc(server.port, {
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
