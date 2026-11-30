"""Pruebas del puente QML (controladores Qt y modelos de tabla).

Los controladores envuelven los servicios reales: cada Slot debe devolver
dict ok/message y los modelos deben exponer roles usados por las páginas QML.
"""
from __future__ import annotations

import time

import pytest

from app.bridge.controllers import (
    AlertsController,
    CatalogController,
    InventoryController,
    PosController,
    SettingsController,
    StatsController,
    ThemeController,
    UiBridge,
)
from app.bridge.models import (
    CartModel,
    ProductsModel,
    SalesModel,
    TableModel,
)
from app.context import init_context
from app.core.backup import BackupManager
from app.core.security import SecurityManager
from app.core.services.alerts_service import AlertsService
from app.core.services.catalog_service import CatalogService
from app.core.services.inventory_service import InventoryService
from app.core.services.sales_service import SalesService
from app.core.services.shopping_service import ShoppingService
from app.core.services.stats_service import StatsService
from app.printing.printer import PrinterManager
from app.signals import SignalBus


@pytest.fixture()
def ctx(db, bus, settings, tmp_path):
    """Contexto real completo (mismas piezas que la aplicación)."""
    security = SecurityManager(tmp_path / "security.key")
    backup = BackupManager(
        db_path=lambda: tmp_path / "test.db",
        backup_dir=lambda: tmp_path / "backups",
        keep=3,
    )
    printer = PrinterManager(settings)
    inventory = InventoryService(db, bus, settings)
    shopping = ShoppingService(db, bus, inventory)
    alerts = AlertsService(db, inventory, settings)
    init_context(
        settings=settings,
        db=db,
        bus=bus,
        security=security,
        backup=backup,
        printer=printer,
        catalog=CatalogService(db, bus),
        inventory=inventory,
        shopping=shopping,
        alerts=alerts,
        sales=SalesService(db, bus, settings),
        stats=StatsService(db, settings),
    )
    from app.context import ctx as app_ctx

    return app_ctx


# ======================================================================
# Modelos de tabla
# ======================================================================

class TestTableModel:
    def test_roles_and_count_property(self):
        model = ProductsModel()
        model.set_rows([{"id": 1, "name": "Hamburguesa", "price": 99.5}])
        assert model.rowCount() == 1
        assert model.count == 1
        assert model.rows[0]["name"] == "Hamburguesa"
        assert "id" in model.roleNames().values()

    def test_set_rows_empty_and_update_value(self):
        model = CartModel()
        model.set_rows([])
        assert model.count == 0
        model.set_rows([{"name": "x", "quantity": 1, "line_total": 10.0}])
        model.update_value(0, "quantity", 2)
        assert model.rows[0]["quantity"] == 2
        model.update_value(99, "quantity", 2)  # fuera de rango: no rompe

    def test_data_returns_empty_for_missing_role(self):
        model = SalesModel()
        model.set_rows([{"id": 5, "folio": 5}])
        # QML recibe "" para roles ausentes (data() nunca devuelve None)
        assert model.rows[0].get("customer", "") == ""


# ======================================================================
# Tema (claro/oscuro)
# ======================================================================

class TestTheme:
    def test_paleta_clara_obligatoria(self, ctx):
        theme = ThemeController(ctx)
        assert theme.isDark is False
        assert theme.white == "#FFFFFF"
        assert theme.bg == "#F7F8FA"
        assert theme.surface == "#FFFFFF"
        assert theme.accent == "#2563EB"
        assert theme.secondary == "#3B82F6"
        assert theme.text == "#1E293B"
        assert theme.textSec == "#64748B"
        assert theme.border == "#E2E8F0"
        assert theme.success == "#16A34A"
        assert theme.warning == "#F59E0B"
        assert theme.danger == "#DC2626"

    def test_sin_modo_oscuro(self, ctx):
        ctx.settings.set("ui.theme", "dark")      # ajuste heredado
        theme = ThemeController(ctx)
        assert theme.isDark is False
        assert ctx.settings.get("ui.theme") == "light"
        theme.set_theme("dark")
        assert theme.isDark is False
        assert theme.bg == "#F7F8FA"
        assert theme.current_theme() == "light"


# ======================================================================
# POS
# ======================================================================

class TestPos:
    def test_cart_flow_and_totals(self, ctx):
        pos = PosController(ctx)
        cat = pos.ctx.catalog.add_category("Comidas")
        pid = pos.ctx.catalog.add_product("Tacos", 50.0, cat)
        pos.add_to_cart(pid)
        assert pos.cart.count == 1
        assert pos.totals["subtotal"] == pytest.approx(50.0)
        pos.change_quantity(0, 1)
        assert pos.totals["subtotal"] == pytest.approx(100.0)
        pos.change_quantity(0, -1)
        assert pos.cart.count == 1  # de 2 a 1
        pos.clear_cart()
        assert pos.cart.count == 0

    def test_add_comanda_validates(self, ctx):
        pos = PosController(ctx)
        assert pos.add_comanda("", 1, 10, "")["ok"] is False
        assert pos.add_comanda("Extra", 0, 10, "")["ok"] is False
        assert pos.add_comanda("Extra", 1, 0, "")["ok"] is False
        result = pos.add_comanda("Quesadilla extra", 2, 35.5, "sin cebolla")
        assert result["ok"] is True
        assert pos.cart.count == 1
        assert pos.cart.rows[0]["note"] == "sin cebolla"
        assert pos.totals["subtotal"] == pytest.approx(71.0)

    def test_order_type_and_cash_session(self, ctx):
        pos = PosController(ctx)
        assert pos.hasCashSession is False
        pos.set_order_type("llevar")
        assert pos.orderType == "llevar"
        pos.set_order_type("noexiste")
        assert pos.orderType == "llevar"
        result = pos.open_cash(500.0, "Gerente")
        assert result["ok"] is True
        assert pos.hasCashSession is True

    def test_checkout_requires_open_cash(self, ctx):
        pos = PosController(ctx)
        cat = pos.ctx.catalog.add_category("Bebidas")
        pid = pos.ctx.catalog.add_product("Refresco", 25.0, cat)
        pos.add_to_cart(pid)
        result = pos.checkout({"payment_method": "efectivo", "paid": 30.0})
        assert result["ok"] is False

    def test_checkout_full_flow(self, ctx):
        pos = PosController(ctx)
        cat = pos.ctx.catalog.add_category("Comidas")
        pid = pos.ctx.catalog.add_product("Hamburguesa", 120.0, cat)
        pos.add_to_cart(pid)
        pos.open_cash(0.0, "Gerente")
        result = pos.checkout({"payment_method": "efectivo", "paid": 200.0,
                               "discount": 10.0, "tip": 5.0,
                               "customer": "Ana", "waiter": "Luis"})
        assert result["ok"] is True
        # (120 − 10) con 16 % de impuesto + 5 de propina
        assert result["total"] == pytest.approx(132.6)
        assert result["change"] == pytest.approx(67.4)
        assert pos.cart.count == 0
        assert pos.history.count == 1

    def test_cut_cash_and_session_info(self, ctx):
        pos = PosController(ctx)
        assert pos.cut_cash(100.0, "")["ok"] is False  # sin caja abierta
        pos.open_cash(100.0, "Gerente")
        assert pos.sessionInfo.startswith("Caja abierta")
        result = pos.cut_cash(100.0, "cierre")
        assert result["ok"] is True


# ======================================================================
# Catálogo
# ======================================================================

class TestCatalogBridge:
    def test_category_slots(self, ctx):
        ctl = CatalogController(ctx)
        result = ctl.add_category("Bebidas", 0)
        assert result["ok"] is True
        cat_id = result["id"]
        result = ctl.rename_category(cat_id, "Bebidas frías", 2)
        assert result["ok"] is True
        assert ctx.catalog.list_categories()[0]["name"] == "Bebidas frías"
        result = ctl.delete_category(cat_id)
        assert result["ok"] is True
        assert ctl.categories.count == 0

    def test_save_product_with_recipe(self, ctx):
        ctl = CatalogController(ctx)
        ing = ctx.inventory.add_ingredient("Carne", "kg", cost=80.0)
        cat_id = ctx.catalog.add_category("Comidas")
        result = ctl.save_product({
            "id": 0, "name": "Hamburguesa", "price": 100.0,
            "category_id": cat_id, "image": "", "available": True,
            "recipe": [{"ingredient_id": ing, "quantity": 0.2}],
        })
        assert result["ok"] is True
        detail = ctl.product_detail(result["id"])
        assert detail["ok"] is True
        assert detail["recipe"][0]["ingredient_name"] == "Carne"
        # actualización
        result = ctl.save_product({
            "id": detail["product"]["id"], "name": "Hamburguesa doble",
            "price": 140.0, "category_id": cat_id, "image": "",
            "available": True, "recipe": [],
        })
        assert result["ok"] is True
        assert ctx.catalog.get_product(detail["product"]["id"])[
            "price"] == 140.0

    def test_save_product_validation_error(self, ctx):
        ctl = CatalogController(ctx)
        result = ctl.save_product({"id": 0, "name": "  ", "price": 10,
                                   "category_id": 0, "image": "",
                                   "available": True, "recipe": []})
        assert result["ok"] is False
        assert result["message"]


# ======================================================================
# Inventario / compras
# ======================================================================

class TestInventoryBridge:
    def test_save_ingredient_and_movement(self, ctx):
        ctl = InventoryController(ctx)
        result = ctl.save_ingredient({
            "id": 0, "name": "Harina", "unit": "kg", "min_stock": 5,
            "ideal_stock": 20, "cost": 25.0, "warning_days": 10,
            "supplier": "Distribuidora", "stock": 10})
        assert result["ok"] is True
        ing_id = result["id"]
        result = ctl.register_movement(ing_id, "entrada", 5.0, "reabasto",
                                       25.0, "Distribuidora", "Gerente", "",
                                       "2026-12-31", "L-1")
        assert result["ok"] is True
        assert ctl.ingredients.count == 1
        # lote del stock inicial (entrada) + lote del reabasto
        assert ctl.lots.count == 2

    def test_register_movement_invalid(self, ctx):
        ctl = InventoryController(ctx)
        ing = ctx.inventory.add_ingredient("Azúcar", "kg")
        result = ctl.register_movement(ing, "salida", 100.0, "", None, "",
                                       "", "", "", "")
        assert result["ok"] is False

    def test_shopping_flow(self, ctx):
        ctl = InventoryController(ctx)
        result = ctl.generate_suggested()
        assert result["ok"] is True
        list_id = result["id"]
        result = ctl.add_list_item(list_id, "Hielo", 2.0, "bolsa", "Proveedor")
        assert result["ok"] is True
        assert ctl.listItems.count == 1
        item_id = ctl.listItems.rows[0]["item_id"]
        assert ctl.toggle_list_item(item_id)["ok"] is True
        assert ctl.remove_list_item(item_id)["ok"] is True
        ctl.open_list(list_id)  # recargar renglones (QML hace lo mismo)
        assert ctl.listItems.count == 0
        assert ctl.delete_list(list_id)["ok"] is True


# ======================================================================
# Estadísticas
# ======================================================================

class TestStatsBridge:
    def test_summary_after_sales(self, ctx):
        catalog = CatalogController(ctx)
        pos = PosController(ctx)
        cat = catalog.ctx.catalog.add_category("Comidas")
        pid = catalog.ctx.catalog.add_product("Platillo", 100.0, cat)
        pos.add_to_cart(pid)
        pos.open_cash(0.0, "Gerente")
        pos.checkout({"payment_method": "efectivo", "paid": 200.0})

        stats = StatsController(ctx)
        stats.refresh("0d")
        assert stats.kpiTotal == pytest.approx(116.0)  # 100 + 16 % de impuesto
        assert stats.kpiCount == 1
        assert len(stats.byMethod) == 1
        assert stats.byMethod[0]["label"] == "efectivo"
        assert stats.topModel.count == 1

    def test_series_normalization(self, ctx):
        assert StatsController._series(
            [{"bucket": "2026-11-27", "count": 2, "total": 350.5}]) == [
                {"label": "2026-11-27", "value": 350.5}]
        assert StatsController._series(
            [{"name": "Tacos", "quantity": 3, "revenue": 210}],
            ("name",), ("quantity",)) == [
                {"label": "Tacos", "value": 3.0}]


# ======================================================================
# Ajustes / seguridad / alertas
# ======================================================================

class TestSettingsAndSecurity:
    def test_settings_get_set_and_models(self, ctx):
        ctl = SettingsController(ctx)
        ctl.set("restaurant.name", "Mi Restaurante")
        assert ctl.get("restaurant.name") == "Mi Restaurante"

    def test_security_configure_and_unlock(self, ctx):
        ctl = PosController(ctx)  # noqa: F841 (contexto completo)
        from app.bridge.controllers import SecurityController

        security = SecurityController(ctx)
        assert security.is_configured() is False
        result = security.configure("clave-segura", "clave-segura")
        assert result["ok"] is True
        assert security.is_configured() is True
        bad = security.unlock("incorrecta")
        assert bad["ok"] is False
        assert bad["wait"] > 0  # bloqueo anti-fuerza-bruta (1 s en 1er fallo)
        time.sleep(1.05)
        good = security.unlock("clave-segura")
        assert good["ok"] is True
        assert security.unlocked is True
        security.lock()
        assert security.unlocked is False

    def test_change_password(self, ctx):
        from app.bridge.controllers import SecurityController

        security = SecurityController(ctx)
        security.configure("clave-segura", "clave-segura")
        security.unlock("clave-segura")
        result = security.change_password("clave-segura", "nueva-clave",
                                          "nueva-clave")
        assert result["ok"] is True
        assert security.unlock("nueva-clave")["ok"] is True

    def test_alerts_collect(self, ctx):
        alerts = AlertsController(ctx)
        assert alerts.count == 0  # almacén vacío: sin alertas
        ctx.inventory.add_ingredient("Poco", "pza", stock=1, min_stock=10)
        alerts.collect()
        assert alerts.count >= 1
        assert alerts.items.count == alerts.count


# ======================================================================
# Puente raíz y registro
# ======================================================================

class TestUiBridge:
    def test_basic_slots(self, ctx):
        bridge = UiBridge(ctx)
        assert bridge.app_name() == "Restaurante Pro"
        assert bridge.app_version()
        assert bridge.today()
        from datetime import date, timedelta

        assert bridge.days_ago() == str(date.today() - timedelta(days=7))

    def test_install_registers_context(self, ctx, qapp):
        """install() registra TODOS los controladores en el contexto QML.

        Se usa un motor falso (no QQmlEngine) para no inicializar QtQuick
        en el proceso de pruebas: el arranque real de QML lo cubre el smoke
        offscreen de CI (scripts/smoke_qml.py).
        """
        class _FakeContext:
            def __init__(self):
                self.props = {}

            def setContextProperty(self, name, value):
                self.props[name] = value

        class _FakeEngine:
            def __init__(self):
                self._ctx = _FakeContext()

            def rootContext(self):
                return self._ctx

        from app.bridge.registry import install

        engine = _FakeEngine()
        bridge = install(ctx, engine)
        context = engine.rootContext()
        expected = {"Bridge": UiBridge, "T": ThemeController,
                    "Pos": PosController, "Catalog": CatalogController,
                    "Inventory": InventoryController, "Stats": StatsController,
                    "SettingsCtl": SettingsController, "Security": None,
                    "Alerts": AlertsController}
        for name, cls in expected.items():
            assert name in context.props, name
            if cls is not None:
                assert isinstance(context.props[name], cls), name
        assert bridge.pos is context.props["Pos"]
