"""Pruebas del rediseño de escritorio: proveedores, gastos, migración v10,
punto de venta (impuesto, método de pago, fotos del ticket) y respaldos."""
from __future__ import annotations

import pytest

from app.bridge.controllers import PosController, SettingsController
from app.context import init_context
from app.core.backup import BackupManager
from app.core.migrations import run_migrations
from app.core.security import SecurityManager
from app.core.services.alerts_service import AlertsService
from app.core.services.business_service import BusinessError, BusinessService
from app.core.services.catalog_service import CatalogService
from app.core.services.inventory_service import InventoryService
from app.core.services.sales_service import SalesService
from app.core.services.shopping_service import ShoppingService
from app.core.services.stats_service import StatsService
from app.printing.printer import PrinterManager


@pytest.fixture()
def svc(db, bus):
    return BusinessService(db, bus)


@pytest.fixture()
def ctx(db, bus, settings, tmp_path):
    inventory = InventoryService(db, bus, settings)
    init_context(
        settings=settings, db=db, bus=bus,
        security=SecurityManager(tmp_path / "security.key"),
        backup=BackupManager(db_path=lambda: tmp_path / "test.db",
                             backup_dir=lambda: tmp_path / "backups", keep=3),
        printer=PrinterManager(settings),
        catalog=CatalogService(db, bus),
        inventory=inventory,
        shopping=ShoppingService(db, bus, inventory),
        alerts=AlertsService(db, inventory, settings),
        sales=SalesService(db, bus, settings),
        stats=StatsService(db, settings),
    )
    from app.context import ctx as app_ctx

    return app_ctx


# ----------------------------------------------------------------------
# Proveedores
# ----------------------------------------------------------------------

class TestSuppliers:
    def test_crud_and_validation(self, svc):
        s = svc.add_supplier("Frutas Cancún", contact="Luis", phone="984 111",
                             email="ventas@frutas.mx", category="Frutas")
        assert s["id"] > 0 and s["name"] == "Frutas Cancún"
        with pytest.raises(BusinessError):
            svc.add_supplier("frutas cancún")          # duplicado sin importar mayúsculas
        with pytest.raises(BusinessError):
            svc.add_supplier("X")                       # nombre muy corto
        with pytest.raises(BusinessError):
            svc.add_supplier("Lácteos", email="no-es-correo")
        updated = svc.update_supplier(s["id"], "Frutas Cancún", phone="984 222", active=False)
        assert updated["phone"] == "984 222" and updated["active"] == 0
        assert svc.supplier_names() == []               # inactivo → fuera del combo
        svc.delete_supplier(s["id"])
        assert svc.get_supplier(s["id"]) is None
        with pytest.raises(BusinessError):
            svc.delete_supplier(s["id"])

    def test_rename_keeps_ingredients_linked(self, svc, db):
        s = svc.add_supplier("Carnes Selectas")
        db.execute("INSERT INTO ingredients (name, unit, supplier) VALUES (?, ?, ?)",
                   ("Carne al pastor", "kg", "Carnes Selectas"))
        assert svc.list_suppliers()[0]["ingredients"] == 1
        svc.update_supplier(s["id"], "Carnes Premium")
        row = db.one("SELECT supplier FROM ingredients WHERE name = 'Carne al pastor'")
        assert row["supplier"] == "Carnes Premium"
        assert svc.list_suppliers()[0]["ingredients"] == 1

    def test_delete_keeps_expenses_without_supplier(self, svc):
        s = svc.add_supplier("Gas del Caribe")
        e = svc.add_expense("Tanque de gas", 850, "Servicios", supplier_id=s["id"])
        assert svc.list_suppliers()[0]["spent"] == pytest.approx(850)
        svc.delete_supplier(s["id"])
        kept = svc.get_expense(e["id"])
        assert kept is not None and kept["supplier_id"] is None and kept["supplier"] == ""


# ----------------------------------------------------------------------
# Gastos
# ----------------------------------------------------------------------

class TestExpenses:
    def test_validation(self, svc):
        with pytest.raises(BusinessError):
            svc.add_expense("Renta", 0)
        with pytest.raises(BusinessError):
            svc.add_expense("Renta", "abc")
        with pytest.raises(BusinessError):
            svc.add_expense("R", 100)
        with pytest.raises(BusinessError):
            svc.add_expense("Renta", 100, method="bitcoin")
        with pytest.raises(BusinessError):
            svc.add_expense("Renta", 100, day="2026-02-30")
        with pytest.raises(BusinessError):
            svc.add_expense("Renta", 100, supplier_id=999)

    def test_filters_and_summary(self, svc):
        svc.add_expense("Renta del local", 12000, "Renta", day="2026-11-01")
        svc.add_expense("Luz", 1800.5, "Servicios", day="2026-11-10")
        svc.add_expense("Agua", 400, "Servicios", day="2026-11-12", method="transferencia")
        svc.add_expense("Renta anterior", 12000, "Renta", day="2026-10-01")
        nov = svc.expense_summary("2026-11-01", "2026-11-30")
        assert nov["count"] == 3
        assert nov["total"] == pytest.approx(14200.5)
        assert nov["by_category"][0] == {"category": "Renta", "total": 12000.0, "count": 1}
        assert len(svc.list_expenses("2026-11-01", "2026-11-30", category="Servicios")) == 2
        assert [r["concept"] for r in svc.list_expenses(search="agua")] == ["Agua"]

    def test_update_and_delete(self, svc):
        e = svc.add_expense("Gas", 500, "Servicios", day="2026-11-05")
        e2 = svc.update_expense(e["id"], "Gas LP", 650, "Servicios", day="2026-11-06")
        assert e2["concept"] == "Gas LP" and e2["amount"] == pytest.approx(650)
        svc.delete_expense(e["id"])
        assert svc.get_expense(e["id"]) is None


def test_migration_v10_seeds_suppliers_from_ingredients(db):
    db.execute_script("DROP TABLE expenses; DROP TABLE suppliers;")
    db.set_user_version(9)
    db.execute("INSERT INTO ingredients (name, unit, supplier) VALUES ('Piña', 'pz', ' Frutas Cancún ')")
    db.execute("INSERT INTO ingredients (name, unit, supplier) VALUES ('Mango', 'pz', 'Frutas Cancún')")
    db.execute("INSERT INTO ingredients (name, unit, supplier) VALUES ('Sal', 'kg', '')")
    assert run_migrations(db, log=lambda m: None) >= 10
    names = [r["name"] for r in db.query("SELECT name FROM suppliers")]
    assert names == ["Frutas Cancún"]


# ----------------------------------------------------------------------
# Punto de venta (rediseño): impuesto, métodos de pago y fotos del ticket
# ----------------------------------------------------------------------

class TestPosRedesign:
    def test_totals_expose_tax_rate_and_units(self, ctx):
        ctx.settings.set("ticket.tax_rate", 8.0)
        pos = PosController(ctx)
        cat = ctx.catalog.add_category("Comidas")
        pid = ctx.catalog.add_product("Tacos", 50.0, cat)
        pos.add_to_cart(pid)
        pos.change_quantity(0, 2)
        assert pos.totals["tax_rate"] == pytest.approx(8.0)
        assert pos.totals["units"] == pytest.approx(3)
        assert pos.totals["subtotal"] == pytest.approx(150.0)

    def test_payment_methods_model(self, ctx):
        pos = PosController(ctx)
        values = [r["value"] for r in pos.paymentMethods.rows]
        assert values == ["efectivo", "tarjeta", "transferencia"]

    def test_cart_rows_carry_photo_without_touching_checkout(self, ctx):
        pos = PosController(ctx)
        cat = ctx.catalog.add_category("Bebidas")
        pid = ctx.catalog.add_product("Horchata", 35.0, cat, image="media/horchata.jpg")
        pos.add_to_cart(pid)
        assert pos.cart.rows[0]["image"] == "media/horchata.jpg"
        pos.open_cash(0.0, "Gerente")
        result = pos.checkout({"payment_method": "tarjeta"})
        assert result["ok"] is True
        sale = ctx.sales.list_sales(limit=1)[0]
        assert sale["payment_method"] == "tarjeta"


# ----------------------------------------------------------------------
# Copias de seguridad
# ----------------------------------------------------------------------

class TestBackups:
    def test_backup_info_kind_and_delete(self, ctx, tmp_path):
        ctl = SettingsController(ctx)
        assert ctl.backupInfo["count"] == 0
        assert ctl.backup_now()["ok"] is True
        info = ctl.backupInfo
        assert info["count"] == 1 and info["keep"] == 3 and info["last"]
        row = ctl.backups.rows[0]
        assert row["kind"] == "Manual"
        # no permite borrar archivos fuera de la carpeta de respaldos
        outsider = tmp_path / "backup_otro.db"
        outsider.write_bytes(b"x")
        assert ctl.delete_backup(str(outsider))["ok"] is False
        assert outsider.exists()
        assert ctl.delete_backup(row["path"])["ok"] is True
        assert ctl.backupInfo["count"] == 0

    def test_set_backup_dir_accepts_urls_and_reset(self, ctx, tmp_path):
        from PySide6.QtCore import QUrl

        ctl = SettingsController(ctx)
        target = tmp_path / "usb" / "respaldos"
        url = QUrl.fromLocalFile(str(target)).toString()
        assert ctl.set_backup_dir(url)["ok"] is True
        assert ctx.settings.get("paths.backup_dir") == str(target)
        assert target.is_dir()
        assert ctl.set_backup_dir("")["ok"] is True
        assert ctx.settings.get("paths.backup_dir") == ""
