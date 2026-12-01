"""Restablecimiento total del software (botón «Restablecer TODO», Ctrl+P).

`factory_reset` deja el programa como recién instalado: borra menú/catálogo,
clientes y puntos, personal de la APK, comandas, ventas, caja, inventario,
compras y los datos del negocio, y BORRA la clave maestra (edición). El
inicio de sesión (licencia por HWID, data/license.json) se conserva. Las
tablas se truncan (no se borra el esquema), así la aplicación sigue
funcionando, solo que vacía.
"""
from __future__ import annotations

import pytest

from app.core.backup import BackupManager
from app.core.security import SecurityManager
from app.core.services.catalog_service import CatalogService
from app.core.services.customer_service import CustomerService
from app.core.services.inventory_service import InventoryService
from app.core.services.maintenance_service import factory_reset
from app.core.services.waiter_service import WaiterService
from app.context import ctx as app_ctx
from app.context import init_context


@pytest.fixture()
def full_ctx(db, bus, settings, tmp_path):
    init_context(
        settings=settings, db=db, bus=bus,
        security=SecurityManager(tmp_path / "security.key"),
        backup=BackupManager(
            db_path=lambda: tmp_path / "t.db",
            backup_dir=lambda: tmp_path / "backups", keep=3),
        printer=None, catalog=CatalogService(db, bus),
        inventory=InventoryService(db, bus, settings),
        shopping=None, alerts=None, sales=None, stats=None,
        customers=CustomerService(db, bus, settings),
        waiters=WaiterService(db, bus))
    return app_ctx


def _populate(full_ctx) -> None:
    """Crea datos en TODAS las tablas de usuario."""
    full_ctx.catalog.add_category("Bebidas")
    full_ctx.db.execute(
        "INSERT INTO products (category_id, name, price) VALUES (1, 'Refresco', 20)")
    full_ctx.inventory.add_ingredient("Azúcar", "kg", stock=5)
    full_ctx.waiters.add_waiter("Juan", "1234", "mesero")
    full_ctx.customers.register("Ana López", "9611111111", "VIP")
    full_ctx.db.execute("INSERT INTO cash_sessions (status) VALUES ('abierta')")
    full_ctx.db.execute(
        "INSERT INTO sales (folio, order_type, payment_method, subtotal, "
        "total, paid, change, cash_session_id) VALUES "
        "(1, 'mesa', 'efectivo', 20, 20, 20, 0, 1)")
    full_ctx.db.execute(
        "INSERT INTO comandas (folio, status) VALUES (1, 'pendiente')")


def test_factory_reset_wipes_everything(full_ctx):
    _populate(full_ctx)

    # Hay datos antes del borrado
    assert full_ctx.db.one("SELECT COUNT(*) n FROM customers")["n"] == 1
    assert full_ctx.db.one("SELECT COUNT(*) n FROM products")["n"] == 1
    assert full_ctx.db.one("SELECT COUNT(*) n FROM waiters")["n"] == 1
    assert full_ctx.db.one("SELECT COUNT(*) n FROM sales")["n"] == 1

    counts = factory_reset(full_ctx)
    assert all(v >= 0 for v in counts.values())

    for table in ("customers", "customer_points", "waiters", "products",
                  "categories", "ingredients", "sales", "cash_sessions",
                  "comandas", "shopping_lists", "movements", "lots",
                  "recipes", "dining_tables", "alert_dismissals"):
        assert full_ctx.db.one(
            f"SELECT COUNT(*) n FROM {table}")["n"] == 0, table


def test_factory_reset_reinicia_ajustes_del_negocio(full_ctx):
    _populate(full_ctx)
    full_ctx.settings.set("restaurant.name", "Mi Restaurante S.A. de C.V.")
    full_ctx.settings.set("loyalty.enabled", True)

    factory_reset(full_ctx)

    # Vuelve a los valores de fábrica (sin nombre ni datos del local)
    assert full_ctx.settings.get("restaurant.name") == "Restaurante Pro"
    assert full_ctx.settings.get("loyalty.enabled") is False
    assert full_ctx.settings.get("restaurant.logo_path") == ""


def test_factory_reset_es_idempotente(db, bus, settings, full_ctx):
    _populate(full_ctx)
    assert factory_reset(full_ctx)
    assert factory_reset(full_ctx)  # segunda pasada sin datos: sin error
    assert full_ctx.db.one("SELECT COUNT(*) n FROM products")["n"] == 0


def test_factory_reset_borra_clave_maestra_conserva_login(db, bus, settings, tmp_path):
    """El restablecer TODO borra la clave maestra pero conserva el acceso:
    el login (licencia) se mantiene y la clave maestra puede recrearse."""
    init_context(
        settings=settings, db=db, bus=bus,
        security=SecurityManager(tmp_path / "security.key"),
        backup=BackupManager(
            db_path=lambda: tmp_path / "t.db",
            backup_dir=lambda: tmp_path / "backups", keep=3),
        printer=None, catalog=None, inventory=None, shopping=None,
        alerts=None, sales=None, stats=None, customers=None, waiters=None)
    c = app_ctx
    c.security.configure("clave1234", "clave1234")
    assert c.security.is_configured() is True
    from app.core.services.customer_service import CustomerService
    c.customers = CustomerService(db, bus, settings)
    c.customers.register("Ana", "9611111111")

    factory_reset(c)

    # La clave maestra (edición) se BORRÓ: hay que volver a crearla
    assert c.security.is_configured() is False
    assert not (tmp_path / "security.key").exists()

    # El acceso sigue disponible: se puede crear una nueva clave maestra
    c.security.configure("nuevaClave2024", "nuevaClave2024")
    assert c.security.is_configured() is True

    # Los datos de usuario quedaron vacíos (desde cero)
    assert db.one("SELECT COUNT(*) n FROM customers")["n"] == 0


def test_customer_update_delete_adjust(db, bus, settings):
    """Edición, baja y ajuste manual de puntos del servicio de clientes."""
    svc = CustomerService(db, bus, settings)
    c = svc.register("Ana", "9611111111", "VIP")
    cid = c["id"]

    svc.adjust_points(cid, 5, "Bono de bienvenida")
    assert svc.get_customer(cid)["points"] == 5
    hist = svc.points_history(cid)
    assert hist[0]["delta"] == 5 and hist[0]["balance"] == 5

    upd = svc.update_customer(cid, "Ana R.", "9622222222", "cliente frecuente")
    assert upd["name"] == "Ana R."
    assert upd["phone"] == "9622222222"
    assert upd["notes"] == "cliente frecuente"

    svc.delete_customer(cid)
    assert db.one("SELECT COUNT(*) n FROM customers")["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM customer_points")["n"] == 0
