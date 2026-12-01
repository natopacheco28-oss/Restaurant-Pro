"""Punto de venta → «Cobrar»: cobro + comanda en un solo paso.

La ventana de cobro llama a `Pos.checkout_with_comanda`: primero se cobra
(si falla no se envía nada a cocina) y luego se crea la comanda con las
partidas que aún no estaban en cocina, con cliente, mesa, mesero y nota.
"""
from __future__ import annotations

import json

import pytest

from app.bridge.controllers import PosController
from app.context import init_context
from app.core.backup import BackupManager
from app.core.security import SecurityManager
from app.core.services.catalog_service import CatalogService
from app.core.services.comanda_service import ComandaService
from app.core.services.customer_service import CustomerService
from app.core.services.sales_service import SalesService


@pytest.fixture()
def ctx(db, bus, settings, tmp_path):
    settings.update({"ticket.tax_rate": 0})
    customers = CustomerService(db, bus, settings)
    init_context(
        settings=settings, db=db, bus=bus,
        security=SecurityManager(tmp_path / "security.key"),
        backup=BackupManager(db_path=lambda: tmp_path / "t.db",
                             backup_dir=lambda: tmp_path / "b", keep=3),
        printer=None, catalog=CatalogService(db, bus), inventory=None,
        shopping=None, alerts=None,
        sales=SalesService(db, bus, settings, customers=customers),
        stats=None, comandas=ComandaService(db, bus), customers=customers)
    from app.context import ctx as app_ctx

    if not app_ctx.catalog.list_products(only_available=True):
        app_ctx.catalog.add_product("Tacos de prueba", 60.0)
        app_ctx.catalog.add_product("Agua de prueba", 25.0)
    return app_ctx


@pytest.fixture()
def pos(ctx):
    ctx.sales.open_session(500.0, opened_by="prueba")
    controller = PosController(ctx)
    controller.clear_cart()
    return controller


def _products(ctx, n=2):
    rows = ctx.catalog.list_products(only_available=True)
    assert len(rows) >= n, "la BD de pruebas necesita productos"
    return rows[:n]


def _items(comanda):
    raw = comanda["items"]
    return raw if isinstance(raw, list) else json.loads(raw)


def _latest(ctx):
    rows = ctx.comandas.list_comandas()
    return max(rows, key=lambda r: r["id"]) if rows else None


def test_cobrar_crea_venta_y_comanda_con_datos(ctx, pos):
    p1, p2 = _products(ctx)
    pos.add_to_cart(int(p1["id"]))
    pos.add_to_cart(int(p1["id"]))
    pos.add_to_cart(int(p2["id"]))
    assert pos.pendingKitchenCount == 2

    r = pos.checkout_with_comanda({
        "payment_method": "efectivo", "paid": 10000,
        "customer": "Laura Prueba", "customer_id": 0,
        "waiter": "Ana", "table": "Mesa 3", "note": "sin cebolla",
        "send_kitchen": True, "print_ticket": False})
    assert r["ok"] is True, r
    assert r["comanda_folio"] > 0
    assert "comanda #" in r["message"]

    sale = ctx.sales.get_sale(int(r["sale_id"]))
    assert sale["customer"] == "Laura Prueba" and sale["customer_id"]
    comanda = _latest(ctx)
    assert comanda["folio"] == r["comanda_folio"]
    assert comanda["table_name"] == "Mesa 3"
    assert comanda["waiter"] == "Ana"
    assert comanda["customer_id"] == sale["customer_id"]       # cliente registrado
    assert comanda["note"].startswith(f"Pagada · venta #{int(r['folio']):06d}")
    assert "sin cebolla" in comanda["note"]
    items = _items(comanda)
    assert [(i["name"], float(i["qty"])) for i in items] == \
        [(p1["name"], 2.0), (p2["name"], 1.0)]
    assert comanda["status"] == "pendiente"                    # va a cocina
    assert pos.cart.count == 0 and pos.pendingKitchenCount == 0


def test_partidas_f2_no_se_reenvian(ctx, pos):
    (p1,) = _products(ctx, 1)
    pos.add_comanda("Concepto F2", 1, 30.0, "")   # ya enviado a cocina
    pos.add_to_cart(int(p1["id"]))
    assert pos.pendingKitchenCount == 1
    r = pos.checkout_with_comanda({"payment_method": "tarjeta", "send_kitchen": True})
    assert r["ok"] is True
    names = [i["name"] for i in _items(_latest(ctx))]
    assert names == [p1["name"]]
    # la venta sí incluye ambas partidas
    sold = [i["product_name"] for i in ctx.sales.get_sale_items(int(r["sale_id"]))]
    assert sorted(sold) == sorted(["Concepto F2", p1["name"]])


def test_todo_ya_en_cocina_no_crea_comanda(ctx, pos):
    pos.add_comanda("Solo F2", 1, 30.0, "")
    before = len(ctx.comandas.list_comandas())
    r = pos.checkout_with_comanda({"payment_method": "efectivo", "send_kitchen": True})
    assert r["ok"] is True and r["comanda_folio"] == 0
    assert len(ctx.comandas.list_comandas()) == before


def test_sin_enviar_a_cocina(ctx, pos):
    (p1,) = _products(ctx, 1)
    pos.add_to_cart(int(p1["id"]))
    before = len(ctx.comandas.list_comandas())
    r = pos.checkout_with_comanda({"payment_method": "efectivo", "send_kitchen": False})
    assert r["ok"] is True and r["comanda_folio"] == 0
    assert len(ctx.comandas.list_comandas()) == before


def test_para_llevar_sin_mesa(ctx, pos):
    (p1,) = _products(ctx, 1)
    pos.set_order_type("llevar")
    pos.add_to_cart(int(p1["id"]))
    r = pos.checkout_with_comanda({"payment_method": "efectivo", "table": "Mesa 9",
                                   "send_kitchen": True})
    assert r["ok"] is True
    comanda = _latest(ctx)
    assert comanda["table_name"] == ""
    assert "Para llevar" in comanda["note"]


def test_cobro_fallido_no_envia_a_cocina(ctx, pos):
    (p1,) = _products(ctx, 1)
    pos.add_to_cart(int(p1["id"]))
    before = len(ctx.comandas.list_comandas())
    r = pos.checkout_with_comanda({"payment_method": "efectivo", "paid": 0.01,
                                   "send_kitchen": True})
    assert r["ok"] is False
    assert len(ctx.comandas.list_comandas()) == before
    assert pos.cart.count == 1                     # el ticket sigue intacto


def test_caja_cerrada_no_cobra_ni_envia(ctx, db, bus):
    controller = PosController(ctx)                # sin abrir caja
    (p1,) = _products(ctx, 1)
    controller.add_to_cart(int(p1["id"]))
    before = len(ctx.comandas.list_comandas())
    r = controller.checkout_with_comanda({"payment_method": "efectivo"})
    assert r["ok"] is False
    assert len(ctx.comandas.list_comandas()) == before


def test_falla_cocina_la_venta_queda_cobrada(ctx, pos, monkeypatch):
    (p1,) = _products(ctx, 1)
    pos.add_to_cart(int(p1["id"]))

    def boom(**kwargs):
        raise RuntimeError("cocina caída")

    monkeypatch.setattr(ctx.comandas, "create_comanda", boom)
    r = pos.checkout_with_comanda({"payment_method": "efectivo", "send_kitchen": True})
    assert r["ok"] is True and r["sale_id"]
    assert r["comanda_error"] == "cocina caída"
    assert pos.cart.count == 0


def test_cliente_existente_por_id(ctx, pos):
    (p1,) = _products(ctx, 1)
    client = ctx.customers.register("Pedro Registrado", "9611112222")
    pos.add_to_cart(int(p1["id"]))
    r = pos.checkout_with_comanda({"payment_method": "efectivo",
                                   "customer": "Pedro Registrado",
                                   "customer_id": client["id"], "send_kitchen": True})
    assert r["ok"] is True
    assert _latest(ctx)["customer_id"] == client["id"]


def test_checkout_normal_sigue_igual(ctx, pos):
    """El cobro clásico (sin comanda) no cambia y no deja la marca interna."""
    pos.add_comanda("F2", 1, 10.0, "")
    r = pos.checkout({"payment_method": "efectivo"})
    assert r["ok"] is True and "cobrada" in r["message"]
    items = ctx.sales.get_sale_items(int(r["sale_id"]))
    assert all("kitchen_sent" not in dict(i) for i in items)
