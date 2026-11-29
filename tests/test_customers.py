"""Pruebas de puntos de fidelidad: clientes, acumulación y ticket.

Regla: por cada $100 de compra el cliente gana 1 punto (1 punto = $1).
La opción se enciende/apaga con `loyalty.enabled` (Ajustes → Seguridad).
"""
from __future__ import annotations

import pytest

from app.core.services.customer_service import CustomerError, CustomerService
from app.printing.ticket_builder import build_ticket_text


@pytest.fixture()
def customers(db, bus, settings):
    return CustomerService(db, bus, settings)


class TestRegister:
    def test_register_basic(self, customers):
        c = customers.register("Ana López", "9611234567")
        assert c["name"] == "Ana López"
        assert c["phone"] == "9611234567"
        assert c["points"] == 0

    def test_register_idempotent_by_phone(self, customers):
        first = customers.register("Ana López", "9611234567")
        again = customers.register("Ana López Gómez", "9611234567")
        assert again["id"] == first["id"]

    def test_register_idempotent_by_name(self, customers):
        first = customers.register("Ana López")
        again = customers.register("ana lópez")
        assert again["id"] == first["id"]

    def test_register_reactivates(self, customers):
        c = customers.register("Ana López")
        customers.set_active(c["id"], False)
        again = customers.register("Ana López")
        assert again["active"] == 1

    def test_invalid_name(self, customers):
        with pytest.raises(CustomerError):
            customers.register("")
        with pytest.raises(CustomerError):
            customers.register("a")

    def test_invalid_phone(self, customers):
        with pytest.raises(CustomerError):
            customers.register("Ana López", "123")

    def test_list_and_search(self, customers):
        customers.register("Ana López", "9611111111")
        customers.register("Beto Ruiz", "9622222222")
        rows = customers.list_customers()
        assert {r["name"] for r in rows} >= {"Ana López", "Beto Ruiz"}
        found = customers.list_customers(search="beto")
        assert [r["name"] for r in found] == ["Beto Ruiz"]
        found_phone = customers.list_customers(search="9622")
        assert [r["name"] for r in found_phone] == ["Beto Ruiz"]

    def test_set_active_hides_from_list(self, customers):
        c = customers.register("Inactivo Pérez")
        customers.set_active(c["id"], False)
        names = [r["name"] for r in customers.list_customers()]
        assert "Inactivo Pérez" not in names


class TestPointsMath:
    def test_disabled_no_points(self, customers):
        assert customers.points_for_total(500) == 0

    def test_hundred_pesos_per_point(self, customers, settings):
        settings.update({"loyalty.enabled": True})
        assert customers.points_for_total(100) == 1
        assert customers.points_for_total(199) == 1
        assert customers.points_for_total(200) == 2
        assert customers.points_for_total(480.50) == 4
        assert customers.points_for_total(0) == 0

    def test_award_updates_balance_and_ledger(self, customers, settings, db):
        settings.update({"loyalty.enabled": True})
        c = customers.register("Ana López")
        customers.award_for_sale(db, sale_id=None, customer_id=c["id"],
                                 total=450)
        row = customers.get_customer(c["id"])
        assert row["points"] == 4
        history = customers.points_history(c["id"])
        assert len(history) == 1
        assert history[0]["delta"] == 4
        assert history[0]["balance"] == 4

    def test_award_accumulates_across_visits(self, customers, settings, db):
        settings.update({"loyalty.enabled": True})
        c = customers.register("Ana López")
        # Los puntos se calculan por VISITA: $150→1, $250→2 (redondeo hacia abajo)
        customers.award_for_sale(db, None, c["id"], 150)
        customers.award_for_sale(db, None, c["id"], 250)
        assert customers.get_customer(c["id"])["points"] == 3


class TestCheckoutIntegration:
    @pytest.fixture()
    def sales(self, db, bus, settings, customers):
        from app.core.services.sales_service import SalesService

        settings.update({"ticket.tax_rate": 0})  # math determinista
        return SalesService(db, bus, settings, customers=customers)

    def _open_session(self, sales):
        return sales.open_session(fund=1000.0)

    def test_checkout_earns_points(self, sales, customers, settings, db):
        settings.update({"loyalty.enabled": True})
        self._open_session(sales)
        c = customers.register("Ana López", "9611234567")
        result = sales.checkout(
            items=[{"name": "Comida", "unit_price": 480, "quantity": 1}],
            order_type="mesa", payment_method="efectivo",
            customer_id=c["id"])
        loyalty = result["loyalty"]
        assert loyalty["registered"] is True
        assert loyalty["earned"] == 4
        assert loyalty["balance"] == 4
        sale = result["sale"]
        assert sale["customer_id"] == c["id"]
        assert sale["customer"] == "Ana López"
        assert sale["points_earned"] == 4
        assert sale["points_balance"] == 4
        assert customers.get_customer(c["id"])["points"] == 4

    def test_checkout_disabled_no_points(self, sales, customers, db):
        # loyalty.enabled False por defecto
        self._open_session(sales)
        c = customers.register("Beto Ruiz")
        result = sales.checkout(
            items=[{"name": "Comida", "unit_price": 500, "quantity": 1}],
            order_type="mesa", payment_method="efectivo",
            customer_id=c["id"])
        assert result["loyalty"]["earned"] == 0
        sale = result["sale"]
        assert sale["points_earned"] == 0
        assert customers.get_customer(c["id"])["points"] == 0

    def test_ticket_shows_points(self, sales, customers, settings):
        settings.update({"loyalty.enabled": True})
        self._open_session(sales)
        c = customers.register("Ana López")
        result = sales.checkout(
            items=[{"name": "Comida", "unit_price": 480, "quantity": 1}],
            order_type="mesa", payment_method="efectivo",
            customer_id=c["id"])
        text = build_ticket_text(result["sale"], result["items"], settings)
        assert "Puntos ganados" in text
        assert "+4" in text
        assert "Balance de puntos" in text
        assert "4 pts" in text
        assert "Cliente: Ana López" in text

    def test_ticket_without_customer_has_no_points_block(
            self, sales, customers, settings):
        settings.update({"loyalty.enabled": True})
        self._open_session(sales)
        result = sales.checkout(
            items=[{"name": "Café", "unit_price": 50, "quantity": 1}],
            order_type="llevar", payment_method="efectivo")
        text = build_ticket_text(result["sale"], result["items"], settings)
        assert "Puntos ganados" not in text


class TestComandaCustomer:
    @pytest.fixture()
    def comandas(self, db, bus):
        from app.core.services.comanda_service import ComandaService

        return ComandaService(db, bus)

    def test_comanda_with_customer(self, comandas, customers):
        c = customers.register("Ana López")
        created = comandas.create_comanda(
            [{"name": "Tacos", "qty": 2}], waiter="Juan",
            table_name="Mesa 1", customer_id=c["id"])
        assert created["customer_id"] == c["id"]
        assert created["customer_name"] == "Ana López"
        assert created["customer_points"] == 0

    def test_comanda_without_customer(self, comandas):
        created = comandas.create_comanda([{"name": "Agua", "qty": 1}])
        assert created["customer_id"] in (0, None)
        assert created["customer_name"] == ""

    def test_comanda_invalid_customer_ignored(self, comandas):
        created = comandas.create_comanda(
            [{"name": "Agua", "qty": 1}], customer_id=999)
        assert created["customer_id"] in (0, None)

    def test_register_emits_customers_changed(self, comandas, customers, bus):
        emitted = []
        bus.customersChanged.connect(lambda: emitted.append(True))
        c = customers.register("Ana López")
        comandas.create_comanda(
            [{"name": "Agua", "qty": 1}], customer_id=c["id"])
        assert len(emitted) >= 1


class TestServerCustomers:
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
        import socket

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        return port

    def _rpc(self, port: int, payload: dict) -> dict:
        import json
        import socket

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

    def test_new_comanda_auto_registers_customer(
            self, comandas, catalog_svc, bus, settings, customers):
        from app.core.network.comanda_server import ComandaServer

        port = self._free_port()
        server = ComandaServer(comandas, catalog_svc, bus, settings,
                               customer_service=customers)
        settings.update({"comandas.enabled": True, "comandas.port": port})
        try:
            assert server.start() is True
            response = self._rpc(port, {
                "action": "new_comanda", "waiter": "Ana", "table": "Mesa 2",
                "items": [{"name": "Agua", "qty": 2}],
                "customer": {"name": "Carlos Pérez", "phone": "9619998888"},
            })
            assert response["ok"] is True
            assert response["customer"]["name"] == "Carlos Pérez"
            assert response["customer"]["points"] == 0
            # El cliente quedó registrado en la PC
            rows = customers.list_customers(search="carlos")
            assert len(rows) == 1
            # Y la comanda lo referencia
            comanda = comandas.get_comanda(response["id"])
            assert comanda["customer_name"] == "Carlos Pérez"
        finally:
            server.stop()

    def test_customers_action_lists_points(
            self, comandas, catalog_svc, bus, settings, customers):
        from app.core.network.comanda_server import ComandaServer

        customers.register("Ana López", "9611234567")
        port = self._free_port()
        server = ComandaServer(comandas, catalog_svc, bus, settings,
                               customer_service=customers)
        settings.update({"comandas.enabled": True, "comandas.port": port})
        try:
            assert server.start() is True
            response = self._rpc(port, {"action": "customers"})
            assert response["ok"] is True
            assert any(r["name"] == "Ana López" for r in response["customers"])
        finally:
            server.stop()


class TestCustomersController:
    @pytest.fixture()
    def ctx(self, db, bus, settings, tmp_path, customers):
        from app.context import init_context
        from app.core.backup import BackupManager
        from app.core.security import SecurityManager

        init_context(
            settings=settings, db=db, bus=bus,
            security=SecurityManager(tmp_path / "security.key"),
            backup=BackupManager(
                db_path=lambda: tmp_path / "test.db",
                backup_dir=lambda: tmp_path / "backups", keep=3),
            printer=None, catalog=None, inventory=None, shopping=None,
            alerts=None, sales=None, stats=None, customers=customers)
        from app.context import ctx as app_ctx

        return app_ctx

    def test_register_and_customer_at(self, ctx):
        from app.bridge.controllers import CustomersController

        ctrl = CustomersController(ctx)
        result = ctrl.register("Ana López", "9611234567")
        assert result["ok"] is True
        assert ctrl.customers.rowCount() == 1
        first = ctrl.customer_at(0)
        assert first["ok"] is True
        assert first["name"] == "Ana López"
        assert first["points"] == 0

    def test_enabled_reflects_setting(self, ctx, settings):
        from app.bridge.controllers import CustomersController

        ctrl = CustomersController(ctx)
        assert ctrl.enabled is False
        settings.update({"loyalty.enabled": True})
        assert ctrl.enabled is True

    def test_set_active(self, ctx):
        from app.bridge.controllers import CustomersController

        ctrl = CustomersController(ctx)
        result = ctrl.register("Ana López", "")
        cid = result["customer"]["id"]
        off = ctrl.set_active(cid, False)
        assert off["ok"] is True
        assert ctrl.customers.rowCount() == 0  # ocultos los inactivos
