"""Controladores Qt (QObject) que exponen los servicios a QML.

Cada controlador envuelve un servicio existente — la lógica de negocio
permanece en `app/core/services` (probada con pytest) — y ofrece Slots,
Properties y Signals para la interfaz QML.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from app.bridge.models import (
    AlertsModel,
    BackupsModel,
    CartModel,
    CategoriesModel,
    ComandasModel,
    CustomersModel,
    WaitersModel,
    DevicesModel,
    TablesModel,
    IngredientsModel,
    LotsModel,
    MovementsModel,
    ProductsModel,
    RecipeModel,
    SaleItemsModel,
    SalesModel,
    ShoppingItemsModel,
    ShoppingListsModel,
    SimplePairsModel,
    StaleModel,
    TableModel,
)
from app.printing.ticket_builder import build_test_ticket_text
from app.signals import SignalBus

ORDER_TYPES = {"mesa": "Mesa", "llevar": "Para llevar", "domicilio": "A domicilio"}
PAYMENT_METHODS = {"efectivo": "Efectivo", "tarjeta": "Tarjeta",
                   "transferencia": "Transferencia"}
MOVEMENT_TYPES = {"entrada": "Entrada", "salida": "Salida", "merma": "Merma",
                  "ajuste": "Ajuste"}
MERMA_REASONS = ["Caducidad", "Daño o rotura", "Error de preparación",
                 "Degustación", "Otros"]
PAPER_WIDTHS = {32: "58 mm (32 col.)", 48: "80 mm (48 col.)"}


def _ok(**kwargs) -> dict:
    return {"ok": True, **kwargs}


def _fail(message: str, **kwargs) -> dict:
    return {"ok": False, "message": str(message), **kwargs}


def resolve_logo_path(settings) -> Optional[str]:
    """Logo del restaurante: personalizado (portable) o asset incluido."""
    from app.core.paths import logo_asset_path, resolve_portable

    stored = str(settings.get("restaurant.logo_path", "") or "")
    if stored:
        resolved = resolve_portable(stored)
        if resolved.exists():
            return str(resolved)
    asset = logo_asset_path()
    return str(asset) if asset.exists() else None


class _Base(QObject):
    """Base con utilidades comunes (ctx y captura de errores)."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx

    def guarded(self, callback, success_message: str = "") -> dict:
        """Ejecuta `callback` capturando excepciones → dict(ok, message)."""
        try:
            result = callback()
            payload = _ok(**(result or {}))
            if success_message:
                payload["message"] = success_message
            return payload
        except Exception as exc:  # noqa: BLE001 — QML recibe el mensaje
            return _fail(exc)

    # Dinero formateado para QML
    @Slot(float, result=str)
    def money(self, value: float) -> str:
        from app.printing.ticket_builder import money

        return money(float(value), self.ctx.settings.get(
            "ticket.currency", "$"))


# ======================================================================
# Tema (claro/oscuro) — paleta completa expuesta como Properties
# ======================================================================

LIGHT = {
    "bg": "#F3F5F8", "surface": "#FFFFFF", "border": "#D5DBE3",
    "text": "#1F2937", "textSec": "#6B7280", "accent": "#2563EB",
    "accentHover": "#1D4ED8", "accentPressed": "#1E40AF",
    "topbar": "#1F3A5F", "topbarText": "#FFFFFF", "success": "#16A34A",
    "danger": "#DC2626", "warning": "#D97706", "disabledBg": "#E5E7EB",
    "disabledText": "#9CA3AF", "rowAlt": "#F8FAFC", "fieldBg": "#FFFFFF",
    "overlay": "rgba(15, 23, 42, 0.45)", "shadow": "rgba(15, 23, 42, 0.18)",
}
DARK = {
    "bg": "#0F172A", "surface": "#1E293B", "border": "#334155",
    "text": "#E2E8F0", "textSec": "#94A3B8", "accent": "#3B82F6",
    "accentHover": "#2563EB", "accentPressed": "#1D4ED8",
    "topbar": "#0B1220", "topbarText": "#E2E8F0", "success": "#22C55E",
    "danger": "#EF4444", "warning": "#F59E0B", "disabledBg": "#1E293B",
    "disabledText": "#64748B", "rowAlt": "#172033", "fieldBg": "#172033",
    "overlay": "rgba(2, 6, 23, 0.65)", "shadow": "rgba(0, 0, 0, 0.5)",
}


class ThemeController(_Base):
    """Tema oscuro elegante y tema claro — conmutables sin reiniciar."""

    themeChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._dark = str(ctx.settings.get("ui.theme", "light")) == "dark"

    def _get(self, key: str) -> str:
        palette = DARK if self._dark else LIGHT
        return palette.get(key, "")

    @staticmethod
    def _prop(name: str, notify):
        def getter(self):
            return self._get(name)
        return Property(str, getter, notify=notify)

    isDark = Property(bool, lambda self: self._dark, notify=themeChanged)
    bg = _prop("bg", themeChanged)
    surface = _prop("surface", themeChanged)
    border = _prop("border", themeChanged)
    text = _prop("text", themeChanged)
    textSec = _prop("textSec", themeChanged)
    accent = _prop("accent", themeChanged)
    accentHover = _prop("accentHover", themeChanged)
    accentPressed = _prop("accentPressed", themeChanged)
    topbar = _prop("topbar", themeChanged)
    topbarText = _prop("topbarText", themeChanged)
    success = _prop("success", themeChanged)
    danger = _prop("danger", themeChanged)
    warning = _prop("warning", themeChanged)
    disabledBg = _prop("disabledBg", themeChanged)
    disabledText = _prop("disabledText", themeChanged)
    rowAlt = _prop("rowAlt", themeChanged)
    fieldBg = _prop("fieldBg", themeChanged)
    overlay = _prop("overlay", themeChanged)

    # --- slots ----------------------------------------------------------
    @Slot(str)
    def set_theme(self, theme: str) -> None:
        dark = theme == "dark"
        if dark == self._dark:
            return
        self._dark = dark
        self.ctx.settings.set("ui.theme", theme)
        self.themeChanged.emit()

    @Slot(result=str)
    def current_theme(self) -> str:
        return "dark" if self._dark else "light"


# ======================================================================
# Caja / POS
# ======================================================================

class PosController(_Base):
    cartChanged = Signal()
    cashChanged = Signal()
    historyChanged = Signal()
    saleCompleted = Signal(int, float, str)   # folio, change, message

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._cart_data: list[dict] = []
        self._order_type = "mesa"
        self._search = ""
        self._category_id: Optional[int] = None

        self._categories = CategoriesModel(self)
        self._products = ProductsModel(self)
        self._cart_model = CartModel(self)
        self._history_model = SalesModel(self)
        self._sale_items_model = SaleItemsModel(self)
        self._order_types = SimplePairsModel(self)
        self._order_types.set_rows(
            [{"label": v, "value": k} for k, v in ORDER_TYPES.items()])
        self._payment_methods = SimplePairsModel(self)
        self._payment_methods.set_rows(
            [{"label": v, "value": k} for k, v in PAYMENT_METHODS.items()])

        self.refresh_categories()
        self.refresh_products()
        self.refresh_cash()
        self.refresh_history()

    # --- properties (modelos para QML) ----------------------------------
    @Property(QObject, constant=True)
    def categories(self):
        return self._categories

    @Property(QObject, constant=True)
    def products(self):
        return self._products

    @Property(QObject, constant=True)
    def cart(self):
        return self._cart_model

    @Property(QObject, constant=True)
    def history(self):
        return self._history_model

    @Property(QObject, constant=True)
    def saleItems(self):
        return self._sale_items_model

    @Property(QObject, constant=True)
    def orderTypes(self):
        return self._order_types

    # --- properties -----------------------------------------------------
    def _get_order(self) -> str:
        return self._order_type

    def _set_order(self, value: str) -> None:
        value = str(value or "mesa").lower()
        if value in ORDER_TYPES and value != self._order_type:
            self._order_type = value
            self.cartChanged.emit()

    orderType = Property(str, _get_order, _set_order, notify=cartChanged)

    @Slot(str)
    def set_order_type(self, value: str) -> None:
        self._set_order(value)

    def _get_totals(self) -> dict:
        subtotal = round(sum(float(i["unit_price"]) * float(i["quantity"])
                             for i in self._cart_data), 2)
        return {"subtotal": subtotal, "count": len(self._cart_data)}

    totals = Property(dict, _get_totals, notify=cartChanged)

    def _get_has_session(self) -> bool:
        return self.ctx.sales.current_session() is not None

    hasCashSession = Property(bool, _get_has_session, notify=cashChanged)

    def _get_session_info(self) -> str:
        session = self.ctx.sales.current_session()
        if not session:
            return "Caja cerrada — abre la caja para vender"
        try:
            totals = self.ctx.sales.session_totals(session["id"])
            info = (f"Caja abierta desde {str(session['opened_at'])[11:16]} · "
                    f"{totals['grand_count']} ventas · "
                    f"{self.money(totals['grand_total'])}")
        except Exception:
            info = "Caja abierta"
        return info

    sessionInfo = Property(str, _get_session_info, notify=cashChanged)

    # --- refresh --------------------------------------------------------
    @Slot()
    def refresh_categories(self) -> None:
        rows = []
        for cat in self.ctx.catalog.list_categories():
            rows.append(dict(cat))
        self._categories.set_rows(rows)

    @Slot(str, result=None)
    def set_search(self, search: str) -> None:
        self._search = search.strip()
        self.refresh_products()

    @Slot("QVariant")
    def set_category(self, category_id) -> None:
        self._category_id = None if category_id in (None, "", "all") \
            else int(category_id)
        self.refresh_products()

    @Slot()
    def refresh_products(self) -> None:
        rows = self.ctx.catalog.list_products(
            search=self._search, category_id=self._category_id,
            only_available=True)
        self._products.set_rows(rows)

    @Slot()
    def refresh_cash(self) -> None:
        self.cashChanged.emit()

    @Slot()
    def refresh_history(self) -> None:
        try:
            self._history_model.set_rows(self.ctx.sales.list_sales(limit=200))
        except Exception:
            self._history_model.set_rows([])
        self.historyChanged.emit()

    # --- carrito --------------------------------------------------------
    def _refresh_cart(self) -> None:
        rows = [dict(item, line_total=round(
            float(item["unit_price"]) * float(item["quantity"]), 2))
            for item in self._cart_data]
        self._cart_model.set_rows(rows)
        self.cartChanged.emit()

    @Slot(int)
    def add_to_cart(self, product_id: int) -> None:
        product = self.ctx.catalog.get_product(int(product_id))
        if product is None:
            return
        for item in self._cart_data:
            if item["product_id"] == int(product_id) and not item["note"]:
                item["quantity"] = round(item["quantity"] + 1, 3)
                self._refresh_cart()
                return
        self._cart_data.append({
            "product_id": int(product_id),
            "name": product["name"],
            "unit_price": float(product["price"]),
            "quantity": 1.0,
            "note": "",
        })
        self._refresh_cart()

    @Slot(str, float, float, str, result="QVariantMap")
    def add_comanda(self, name: str, quantity: float, price: float,
                    note: str) -> dict:
        name = name.strip()
        if not name:
            return _fail("Escribe el nombre del concepto.")
        if price <= 0:
            return _fail("El precio debe ser mayor a 0.")
        if quantity <= 0:
            return _fail("La cantidad debe ser mayor a 0.")
        self._cart_data.append({
            "product_id": None,
            "name": name,
            "unit_price": round(float(price), 2),
            "quantity": float(quantity),
            "note": note.strip(),
        })
        self._refresh_cart()
        return _ok(message=f"{name} agregado al ticket")

    @Slot(int, int)
    def change_quantity(self, row: int, delta: int) -> None:
        if not (0 <= row < len(self._cart_data)):
            return
        new_qty = round(self._cart_data[row]["quantity"] + delta, 3)
        if new_qty <= 0:
            self._cart_data.pop(row)
        else:
            self._cart_data[row]["quantity"] = new_qty
        self._refresh_cart()

    @Slot(int, str)
    def set_note(self, row: int, note: str) -> None:
        if 0 <= row < len(self._cart_data):
            self._cart_data[row]["note"] = note.strip()
            self._refresh_cart()

    @Slot(int)
    def remove_row(self, row: int) -> None:
        if 0 <= row < len(self._cart_data):
            self._cart_data.pop(row)
            self._refresh_cart()

    @Slot()
    def clear_cart(self) -> None:
        self._cart_data.clear()
        self._refresh_cart()

    # --- cobro ----------------------------------------------------------
    @Slot("QVariantMap", result="QVariantMap")
    def checkout(self, args: dict) -> dict:
        """Cobra el ticket actual y opcionalmente imprime. Devuelve resultado."""
        method = str(args.get("payment_method") or "efectivo")
        discount_type = str(args.get("discount_type") or "amount")
        discount = float(args.get("discount") or 0)
        tip = float(args.get("tip") or 0)
        paid = args.get("paid")
        paid = None if paid in (None, "") else float(paid)
        customer = str(args.get("customer") or "")
        waiter = str(args.get("waiter") or "")
        note = str(args.get("note") or "")
        try:
            customer_id = int(args.get("customer_id") or 0)
        except (TypeError, ValueError):
            customer_id = 0
        do_print = bool(args.get("print_ticket") or False)

        if discount_type == "percent":
            subtotal = round(sum(float(i["unit_price"]) * float(i["quantity"])
                                 for i in self._cart_data), 2)
            discount = round(subtotal * discount / 100.0, 2)

        def run():
            result = self.ctx.sales.checkout(
                items=[dict(i) for i in self._cart_data],
                order_type=self._order_type,
                payment_method=method,
                discount=discount,
                tip=tip,
                paid=paid,
                waiter=waiter,
                customer=customer,
                note=note,
                customer_id=customer_id,
            )
            self._cart_data.clear()
            self._refresh_cart()
            self.refresh_history()
            self.refresh_cash()
            payload = {
                "folio": result["sale"]["folio"],
                "change": float(result["sale"]["change"]),
                "total": float(result["sale"]["total"]),
                "sale_id": result["sale"]["id"],
                "low_stock": ", ".join(result["low_stock"]),
            }
            loyalty = result.get("loyalty")
            if loyalty and loyalty.get("registered"):
                payload["loyalty"] = {
                    "name": loyalty.get("name", ""),
                    "earned": int(loyalty.get("earned", 0)),
                    "balance": int(loyalty.get("balance", 0))}
            return payload

        payload = self.guarded(run)
        if payload.get("ok"):
            message = (f"Venta #{int(payload['folio']):06d} cobrada — "
                       f"cambio {self.money(payload.get('change', 0))}")
            self.saleCompleted.emit(
                int(payload.get("folio", 0)), float(payload.get("change", 0)),
                message)
            if do_print:
                self._print_sale(payload.get("sale_id"))
        return payload

    def _print_sale(self, sale_id) -> None:
        """Impresión directa (sin ventanas) del ticket de la venta."""
        try:
            sale = self.ctx.sales.get_sale(int(sale_id))
            items = self.ctx.sales.get_sale_items(int(sale_id))
            from app.printing.ticket_builder import build_ticket_text

            text = build_ticket_text(sale, items, self.ctx.settings)
            self.ctx.printer.print_sale_ticket(text)
        except Exception:
            # La impresión nunca debe romper el flujo de cobro
            pass

    # --- caja -----------------------------------------------------------
    @Slot(float, str, result="QVariantMap")
    def open_cash(self, fund: float, opened_by: str) -> dict:
        return self.guarded(
            lambda: {"session": self.ctx.sales.open_session(
                float(fund), opened_by=opened_by)},
            "Caja abierta")

    @Slot(float, str, result="QVariantMap")
    def cut_cash(self, counted: float, note: str) -> dict:
        session = self.ctx.sales.current_session()
        if session is None:
            return _fail("No hay caja abierta.")
        result = self.guarded(
            lambda: {"summary": self.ctx.sales.close_session(
                session["id"], float(counted), note=note)},
            "Corte de caja realizado")
        self.refresh_cash()
        return result

    @Slot(int)
    def load_sale_items(self, sale_id: int) -> None:
        try:
            self._sale_items_model.set_rows(
                self.ctx.sales.get_sale_items(int(sale_id)))
        except Exception:
            self._sale_items_model.set_rows([])

    @Slot(int, result="QVariantMap")
    def reprint(self, sale_id: int) -> dict:
        try:
            sale = self.ctx.sales.get_sale(int(sale_id))
            items = self.ctx.sales.get_sale_items(int(sale_id))
            from app.printing.ticket_builder import build_ticket_text

            text = build_ticket_text(sale, items, self.ctx.settings)
            ok, message = self.ctx.printer.print_sale_ticket(text)
            return _ok(ok=ok, message=message)
        except Exception as exc:
            return _fail(exc)


# ======================================================================
# Catálogo
# ======================================================================

class CatalogController(_Base):
    dataChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._search = ""
        self._categories = CategoriesModel(self)
        self._products = ProductsModel(self)
        self._recipe = RecipeModel(self)
        self.refresh()

    # --- properties (modelos para QML) ----------------------------------
    @Property(QObject, constant=True)
    def categories(self):
        return self._categories

    @Property(QObject, constant=True)
    def products(self):
        return self._products

    @Slot(str)
    def set_search(self, search: str) -> None:
        self._search = search.strip()
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        self._categories.set_rows(self.ctx.catalog.list_categories())
        self._products.set_rows(self.ctx.catalog.list_products(
            search=self._search))
        self.dataChanged.emit()

    @Slot(result="QVariantList")
    def category_options(self) -> list:
        return [{"label": c["name"], "value": c["id"]}
                for c in self.ctx.catalog.list_categories()]

    @Slot(str, float, result="QVariantMap")
    def add_category(self, name: str, sort: float = 0) -> dict:
        return self.guarded(
            lambda: {"id": self.ctx.catalog.add_category(name, int(sort))},
            "Categoría agregada")

    @Slot(int, str, float, result="QVariantMap")
    def rename_category(self, category_id: int, name: str, sort: float) -> dict:
        return self.guarded(lambda: (
            self.ctx.catalog.update_category(int(category_id), name,
                                             int(sort)), {}) and {},
            "Categoría actualizada")

    @Slot(int, result="QVariantMap")
    def delete_category(self, category_id: int) -> dict:
        return self.guarded(lambda: (
            self.ctx.catalog.delete_category(int(category_id)), {}) and {},
            "Categoría eliminada")

    @Slot(int, result="QVariantMap")
    def product_detail(self, product_id: int) -> dict:
        product = self.ctx.catalog.get_product(int(product_id))
        if product is None:
            return _fail("Producto no encontrado")
        recipe = self.ctx.catalog.get_recipe(int(product_id))
        return _ok(product=dict(product), recipe=recipe)

    @Slot("QVariantMap", result="QVariantMap")
    def save_product(self, args: dict) -> dict:
        product_id = args.get("id")
        name = str(args.get("name") or "").strip()
        price = float(args.get("price") or 0)
        category_id = args.get("category_id")
        category_id = None if category_id in (None, "", 0) else int(category_id)
        image = str(args.get("image") or "")
        available = bool(args.get("available") or False)
        recipe = args.get("recipe") or []

        def run():
            # La foto se copia a data/imgs/productos (portable): no se pierde
            # si el original se mueve y la APK recibe su miniatura.
            from app.core.network.menu_sync import store_product_image

            stored_image = store_product_image(image)
            recipe_tuples = [
                (int(r["ingredient_id"]), float(r["quantity"])) for r in recipe
            ]
            if product_id in (None, "", 0):
                new_id = self.ctx.catalog.add_product(
                    name, price, category_id=category_id, image=stored_image,
                    available=available)
                if recipe_tuples:
                    self.ctx.catalog.set_recipe(int(new_id), recipe_tuples)
                return {"id": new_id}
            self.ctx.catalog.update_product(
                int(product_id), name, price, category_id=category_id,
                image=stored_image, available=available)
            self.ctx.catalog.set_recipe(int(product_id), recipe_tuples)
            return {"id": int(product_id)}

        payload = self.guarded(run, "Producto guardado")
        if payload.get("ok"):
            self.refresh()
        return payload

    @Slot(int, bool, result="QVariantMap")
    def set_available(self, product_id: int, available: bool) -> dict:
        return self.guarded(lambda: (
            self.ctx.catalog.set_product_available(int(product_id), available),
            {}) and {}, "Disponibilidad actualizada")

    @Slot(int, result="QVariantMap")
    def delete_product(self, product_id: int) -> dict:
        payload = self.guarded(lambda: (
            self.ctx.catalog.delete_product(int(product_id)), {}) and {},
            "Producto eliminado")
        if payload.get("ok"):
            self.refresh()
        return payload


# ======================================================================
# Inventario (almacén)
# ======================================================================

class InventoryController(_Base):
    dataChanged = Signal()
    typeFilterChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._search = ""
        self._type_filter = ""
        self._ingredients = IngredientsModel(self)
        self._movements = MovementsModel(self)
        self._filtered_movements = MovementsModel(self)
        self._lots = LotsModel(self)
        self._stale = StaleModel(self)
        self._lists = ShoppingListsModel(self)
        self._list_items = ShoppingItemsModel(self)
        self._movement_types = SimplePairsModel(self)
        self._movement_types.set_rows(
            [{"label": v, "value": k} for k, v in MOVEMENT_TYPES.items()])
        self._merma_reasons = SimplePairsModel(self)
        self._merma_reasons.set_rows(
            [{"label": r, "value": r} for r in MERMA_REASONS])
        self._inventory_value = 0.0
        self.refresh()

    # --- properties (modelos para QML) ----------------------------------
    @Property(QObject, constant=True)
    def ingredients(self):
        return self._ingredients

    @Property(QObject, constant=True)
    def movements(self):
        return self._movements

    @Property(QObject, constant=True)
    def filteredMovements(self):
        return self._filtered_movements

    @Property(QObject, constant=True)
    def lots(self):
        return self._lots

    @Property(QObject, constant=True)
    def stale(self):
        return self._stale

    @Property(QObject, constant=True)
    def lists(self):
        return self._lists

    @Property(QObject, constant=True)
    def listItems(self):
        return self._list_items

    @Property(QObject, constant=True)
    def movementTypes(self):
        return self._movement_types

    @Property(QObject, constant=True)
    def mermaReasons(self):
        return self._merma_reasons

    def _get_inventory_value(self) -> float:
        return self._inventory_value

    inventoryValue = Property(float, _get_inventory_value,
                              notify=dataChanged)

    @Slot(str)
    def set_search(self, search: str) -> None:
        self._search = search.strip()
        self.refresh()

    @Slot(str)
    def set_type_filter(self, itype: str) -> None:
        """Filtra la lista de insumos por tipo/categoría ("" = todos)."""
        self._type_filter = (itype or "").strip()
        self.typeFilterChanged.emit()
        self.refresh()

    def _get_type_filter(self) -> str:
        return self._type_filter

    typeFilter = Property(str, _get_type_filter, notify=typeFilterChanged)

    @Slot(result="QVariantList")
    def type_options(self) -> list:
        """Tipos de insumo existentes (para el Combo de filtro/diálogo)."""
        try:
            return self.ctx.inventory.ingredient_types()
        except Exception:
            return []

    @Slot()
    def refresh(self) -> None:
        self._ingredients.set_rows(self.ctx.inventory.list_ingredients(
            search=self._search, itype=self._type_filter))
        self.refresh_movements()
        self.refresh_lots()
        self.refresh_stale()
        self.refresh_lists()
        try:
            self._inventory_value = float(
                self.ctx.inventory.inventory_value())
        except Exception:
            self._inventory_value = 0.0
        self.dataChanged.emit()

    @Slot()
    def refresh_movements(self) -> None:
        try:
            rows = self.ctx.inventory.list_movements(limit=200)
        except Exception:
            rows = []
        self._movements.set_rows(rows)
        self._filtered_movements.set_rows(rows)

    @Slot(int, str, str, str, str)
    def filter_movements(self, ingredient_id, mtype: str, since: str,
                         until: str, reason_search: str) -> None:
        """Aplica filtros del kardex y llena `filtered_movements`."""
        try:
            rows = self.ctx.inventory.list_movements(
                limit=500,
                ingredient_id=None if ingredient_id in (None, "", 0)
                else int(ingredient_id),
                since=since or None, until=until or None,
                mtype=mtype or None, reason_search=reason_search or "")
        except Exception:
            rows = []
        self._filtered_movements.set_rows(rows)

    @Slot()
    def refresh_lots(self) -> None:
        try:
            # list_lots ya calcula estado, days_left y valor por lote
            self._lots.set_rows(
                self.ctx.inventory.list_lots(only_active=True))
        except Exception:
            self._lots.set_rows([])

    @Slot()
    def refresh_stale(self) -> None:
        try:
            self._stale.set_rows(self.ctx.inventory.stale_ingredients())
        except Exception:
            self._stale.set_rows([])

    @Slot("QVariantMap", result="QVariantMap")
    def save_ingredient(self, args: dict) -> dict:
        ingredient_id = args.get("id")
        name = str(args.get("name") or "").strip()
        unit = str(args.get("unit") or "pza")
        itype = str(args.get("itype") or "").strip()
        min_stock = float(args.get("min_stock") or 0)
        ideal = float(args.get("ideal_stock") or 0)
        cost = float(args.get("cost") or 0)
        supplier = str(args.get("supplier") or "")
        warn_days = float(args.get("warning_days") or 0)
        stock = float(args.get("stock") or 0)

        def run():
            if ingredient_id in (None, "", 0):
                new_id = self.ctx.inventory.add_ingredient(
                    name, unit, stock=stock, min_stock=min_stock, cost=cost,
                    ideal_stock=ideal, supplier=supplier,
                    warning_days=warn_days, itype=itype)
                return {"id": new_id}
            self.ctx.inventory.update_ingredient(
                int(ingredient_id), name=name, unit=unit, min_stock=min_stock,
                ideal_stock=ideal, cost=cost, supplier=supplier,
                warning_days=warn_days, itype=itype)
            return {"id": int(ingredient_id)}

        payload = self.guarded(run, "Insumo guardado")
        if payload.get("ok"):
            self.refresh()
        return payload

    @Slot(int, result="QVariantMap")
    def ingredient_detail(self, ingredient_id: int) -> dict:
        row = self.ctx.inventory.get_ingredient(int(ingredient_id))
        if row is None:
            return _fail("Insumo no encontrado")
        return _ok(ingredient=dict(row))

    @Slot(int, result="QVariantMap")
    def delete_ingredient(self, ingredient_id: int) -> dict:
        payload = self.guarded(lambda: (
            self.ctx.inventory.delete_ingredient(int(ingredient_id)), {}) and {},
            "Insumo eliminado")
        if payload.get("ok"):
            self.refresh()
        return payload

    @Slot(int, str, float, str, str, str, str, str, "QVariant", "QVariant",
          result="QVariantMap")
    def register_movement(self, ingredient_id: int, mtype: str,
                          quantity: float, note: str, unit_cost, supplier: str,
                          user: str, reason: str, expiration=None,
                          lot_number=None) -> dict:
        payload = self.guarded(lambda: {
            **self.ctx.inventory.register_movement(
                int(ingredient_id), mtype, float(quantity), note=note,
                unit_cost=None if unit_cost in (None, "") else float(unit_cost),
                supplier=supplier, user=user, reason=reason,
                expiration=expiration or None,
                lot_number=(str(lot_number) if lot_number else "") or None)})
        if payload.get("ok"):
            self.refresh()
        return payload

    @Slot(result="QVariantList")
    def ingredient_options(self) -> list:
        return [{"label": f"{r['name']} ({r['unit']})", "value": r["id"]}
                for r in self.ctx.inventory.list_ingredients()]

    # --- compras --------------------------------------------------------
    @Slot()
    def refresh_lists(self) -> None:
        self._lists.set_rows(self.ctx.shopping.list_lists(limit=50))

    @Slot(int)
    def open_list(self, list_id: int) -> None:
        payload = self.ctx.shopping.get_list(int(list_id)) or {}
        items = [dict(row, item_id=row.get("id"))
                 for row in (payload.get("items") or [])]
        self._list_items.set_rows(items)

    @Slot(int, result="QVariantMap")
    def delete_list(self, list_id: int) -> dict:
        payload = self.guarded(lambda: (
            self.ctx.shopping.delete_list(int(list_id)), {}) and {},
            "Lista eliminada")
        if payload.get("ok"):
            self.refresh_lists()
        return payload

    @Slot(int, str, result="QVariantMap")
    def set_list_status(self, list_id: int, status: str) -> dict:
        payload = self.guarded(lambda: (
            self.ctx.shopping.set_status(int(list_id), status), {}) and {},
            "Estado actualizado")
        if payload.get("ok"):
            self.refresh_lists()
        return payload

    @Slot(result="QVariantMap")
    def generate_suggested(self) -> dict:
        payload = self.guarded(
            lambda: {"id": self.ctx.shopping.create_list(
                self.ctx.shopping.suggested_items(),
                note=f"Sugerida {date.today().isoformat()}")},
            "Lista sugerida creada")
        if payload.get("ok"):
            self.refresh_lists()
        return payload

    @Slot(int, str, float, str, str, result="QVariantMap")
    def add_list_item(self, list_id: int, name: str, quantity: float,
                      unit: str, supplier: str) -> dict:
        payload = self.guarded(lambda: {"item_id": self.ctx.shopping.add_item(
            int(list_id),
            {"name": name, "quantity": quantity, "unit": unit,
             "supplier": supplier})}, "Renglón agregado")
        if payload.get("ok"):
            self.open_list(int(list_id))
        return payload

    @Slot(int, result="QVariantMap")
    def remove_list_item(self, item_id: int) -> dict:
        return self.guarded(lambda: (
            self.ctx.shopping.remove_item(int(item_id)), {}) and {},
            "Renglón eliminado")

    @Slot(int, result="QVariantMap")
    def toggle_list_item(self, item_id: int) -> dict:
        return self.guarded(lambda: (
            self.ctx.shopping.toggle_checked(int(item_id)), {}) and {})

    @Slot(int, str, str, str, result="QVariantMap")
    def update_list_item(self, item_id: int, quantity: str, cost: str,
                         supplier: str) -> dict:
        qty = None if quantity in (None, "") else float(quantity)
        est = None if cost in (None, "") else float(cost)
        return self.guarded(lambda: (
            self.ctx.shopping.update_item(int(item_id), quantity=qty,
                                          estimated_cost=est,
                                          supplier=supplier or None), {}) and {})

    @Slot(int, str, str, result="QVariantMap")
    def convert_list(self, list_id: int, user: str, _fmt=None) -> dict:
        payload = self.guarded(
            lambda: {**self.ctx.shopping.convert_to_entries(
                int(list_id), user=user)},
            "Lista convertida en entradas")
        if payload.get("ok"):
            self.refresh()
        return payload

    @Slot(result="QVariantMap")
    def print_shopping_list(self) -> dict:
        """Imprime la lista más reciente como ticket (58/80)."""
        try:
            header = self.ctx.shopping.latest_list()
            if header is None:
                return _fail("No hay listas de compras")
            items = (self.ctx.shopping.get_list(header["id"]) or {}).get(
                "items") or []
            total = sum(float(it["quantity"]) * float(it.get(
                "estimated_cost") or 0) for it in items)
            lines = ["LISTA DE COMPRAS", "-" * 32]
            for it in items:
                lines.append(f"{it['quantity']:g} {it['unit']} {it['name']}")
                if it.get("supplier"):
                    lines.append(f"  Prov: {it['supplier']}")
            lines += ["-" * 32, f"Renglones: {len(items)}",
                      f"Estimado: ${total:,.2f}", "", ""]
            text = "\n".join(lines)
            ok, message = self.ctx.printer.print_sale_ticket(text)
            return _ok(ok=ok, message=message)
        except Exception as exc:
            return _fail(exc)


# ======================================================================
# Estadísticas
# ======================================================================

class StatsController(_Base):
    statsChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._sales: dict = {}
        self._warehouse: dict = {}
        self._top_model = TableModel(["pos", "label", "value"], self)
        self._last_preset = "0d"
        self.refresh("0d")
        # Las estadísticas se actualizan SOLO al registrar una venta
        try:
            ctx.bus.salesChanged.connect(self._on_sales_changed)
        except Exception:
            pass

    def _on_sales_changed(self) -> None:
        try:
            self.refresh(self._last_preset)
        except Exception:
            pass

    @Property(QObject, constant=True)
    def topModel(self):
        return self._top_model

    @Slot(str)
    def refresh(self, preset: str = "7d") -> None:
        self._last_preset = str(preset or "7d")
        today = date.today()
        if preset == "0d":
            date_from = date_to = today.isoformat()
        elif preset == "30d":
            date_from = (today - timedelta(days=30)).isoformat()
            date_to = today.isoformat()
        elif preset == "mes":
            date_from = today.replace(day=1).isoformat()
            date_to = today.isoformat()
        else:  # 7d
            date_from = (today - timedelta(days=6)).isoformat()
            date_to = today.isoformat()
        self.refresh_range(date_from, date_to)

    @Slot(str, str)
    def refresh_range(self, date_from: str, date_to: str) -> None:
        try:
            self._sales = self.ctx.stats.summary(date_from, date_to)
            self._warehouse = self.ctx.stats.warehouse_summary(
                date_from, date_to)
        except Exception:
            self._sales, self._warehouse = {}, {}
        top = []
        for i, row in enumerate((self._sales or {}).get("top_products") or [],
                                start=1):
            top.append({"pos": i, "label": row.get("name") or "",
                        "value": float(row.get("quantity") or 0)})
        self._top_model.set_rows(top)
        self.statsChanged.emit()

    @staticmethod
    def _series(rows, label_keys=("bucket", "name"),
                value_keys=("total", "revenue", "quantity")) -> list:
        """Normaliza filas de estadísticas → [{label, value}] para QML."""
        out = []
        for row in rows or []:
            label = ""
            for key in label_keys:
                if row.get(key) not in (None, ""):
                    label = str(row[key])
                    break
            value = 0.0
            for key in value_keys:
                if row.get(key) not in (None, ""):
                    value = float(row[key])
                    break
            out.append({"label": label, "value": value})
        return out

    def _prop_series(key, label_keys, value_keys, notify):
        def getter(self):
            return self._series((self._sales or {}).get(key)
                                or (self._warehouse or {}).get(key) or [],
                                label_keys, value_keys)
        return Property("QVariantList", getter, notify=notify)

    def _prop_kpi(key, notify):
        def getter(self):
            return float(((self._sales or {}).get("kpi") or {})
                         .get(key, 0) or 0)
        return Property(float, getter, notify=notify)

    kpiTotal = _prop_kpi("total_sales", statsChanged)
    kpiCount = _prop_kpi("ticket_count", statsChanged)
    kpiAvg = _prop_kpi("avg_ticket", statsChanged)
    kpiItems = _prop_kpi("items_sold", statsChanged)
    byDay = _prop_series("by_day", ("bucket", "name"),
                         ("total", "revenue", "quantity"), statsChanged)
    byHour = _prop_series("by_hour", ("bucket",), ("total",), statsChanged)
    byMethod = _prop_series("by_method", ("bucket", "name"),
                            ("total", "revenue", "quantity"), statsChanged)
    byOrderType = _prop_series("by_order_type", ("bucket", "name"),
                               ("total", "revenue", "quantity"), statsChanged)
    topProducts = _prop_series("top_products", ("name",), ("quantity",),
                               statsChanged)
    mermaByReason = _prop_series("merma_by_reason",
                                 ("reason", "bucket", "name"),
                                 ("total", "revenue", "quantity"), statsChanged)
    consumptionByIngredient = _prop_series(
        "consumption_by_ingredient", ("name", "bucket"),
        ("quantity", "total"), statsChanged)
    movementsByDay = _prop_series("movements_by_day", ("bucket", "day", "name"),
                                  ("count",), statsChanged)

    def _prop_wh_number(key, notify):
        def getter(self):
            return float((self._warehouse or {}).get(key, 0) or 0)
        return Property(float, getter, notify=notify)

    inventoryValue = _prop_wh_number("inventory_value", statsChanged)
    lowCount = _prop_wh_number("low_count", statsChanged)
    expiredCount = _prop_wh_number("expired_count", statsChanged)
    expiringCount = _prop_wh_number("expiring_count", statsChanged)
    staleCount = _prop_wh_number("stale_count", statsChanged)
    staleValue = _prop_wh_number("stale_value", statsChanged)
    mermaValue = _prop_wh_number("merma_value", statsChanged)

    @Slot(str, str, str, result="QVariantMap")
    def export(self, path: str, date_from: str, date_to: str) -> dict:
        """Exporta ventas (.xlsx o .csv) al archivo elegido en el diálogo QML."""
        try:
            rows = self.ctx.sales.list_sales(date_from, date_to, limit=10000)
            headers = ["folio", "fecha", "tipo", "metodo", "subtotal",
                       "descuento", "impuesto", "propina", "total", "cliente"]
            data = [[r["folio"], str(r["datetime"])[:19], r["order_type"],
                     r["payment_method"], r["subtotal"], r["discount"],
                     r["tax"], r["tip"], r["total"], r.get("customer") or ""]
                    for r in rows]
            if path.lower().endswith(".csv"):
                from app.core.export import rows_to_csv

                rows_to_csv(path, headers, data)
            else:
                from app.core.export import rows_to_excel

                rows_to_excel(path, "Ventas", headers, data)
            return _ok(saved=path, message="Archivo exportado")
        except Exception as exc:
            return _fail(exc)


# ======================================================================
# Ajustes / respaldos / impresión
# ======================================================================

class SettingsController(_Base):
    settingsChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._printers = SimplePairsModel(self)
        self._backups = BackupsModel(self)
        self.refresh_printers()
        self.refresh_backups()

    def _get_loyalty(self) -> bool:
        try:
            return bool(self.ctx.settings.get("loyalty.enabled", False))
        except Exception:
            return False

    # Puntos de fidelidad (Ajustes → Seguridad): lectura en vivo para QML
    loyaltyEnabled = Property(bool, _get_loyalty, notify=settingsChanged)

    @Property(QObject, constant=True)
    def printers(self):
        return self._printers

    @Property(QObject, constant=True)
    def backups(self):
        return self._backups

    @Slot()
    def refresh_printers(self) -> None:
        from app.printing.printer import list_printers

        try:
            self._printers.set_rows([{"label": p, "value": p}
                                     for p in list_printers()])
        except Exception:
            self._printers.set_rows([])

    @Slot()
    def refresh_backups(self) -> None:
        rows = []
        try:
            for path in self.ctx.backup.list_backups():
                rows.append({
                    "path": str(path), "name": path.name,
                    "size_kb": round(path.stat().st_size / 1024, 1),
                    "modified": path.stat().st_mtime})
        except Exception:
            pass
        self._backups.set_rows(rows)

    @Slot(str, result="QVariant")
    def get(self, key: str) -> Any:
        return self.ctx.settings.get(key)

    @Slot(str, "QVariant")
    def set(self, key: str, value: Any) -> None:
        self.ctx.settings.set(key, value)
        self.settingsChanged.emit()

    @Slot(result="QVariantList")
    def printer_options(self) -> list:
        return [{"label": p or "(predeterminada de Windows)", "value": p}
                for p in {row["value"] for row in self._printers.rows}]

    @Slot(result="QVariantMap")
    def test_print(self) -> dict:
        try:
            text = build_test_ticket_text(self.ctx.settings)
            ok, message = self.ctx.printer.print_sale_ticket(text)
            return _ok(ok=ok, message=message)
        except Exception as exc:
            return _fail(exc)

    @Slot(result="QVariantMap")
    def backup_now(self) -> dict:
        payload = self.guarded(lambda: {"name": self.ctx.backup.backup_now(
            "manual").name}, "Respaldo creado")
        if payload.get("ok"):
            self.refresh_backups()
        return payload

    @Slot(str, result="QVariantMap")
    def restore_backup(self, path: str) -> dict:
        from pathlib import Path

        payload = self.guarded(lambda: {"restored": self.ctx.backup.restore(
            Path(path)).name}, "Respaldo restaurado (reinicie el programa)")
        return payload


# ======================================================================
# Seguridad / mantenimiento
# ======================================================================

class SecurityController(_Base):
    unlockedChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.bus = self.ctx.bus
        self.bus.editModeChanged.connect(lambda _on: self.unlockedChanged.emit())

    def _get_unlocked(self) -> bool:
        return bool(self.ctx.security.is_unlocked)

    unlocked = Property(bool, _get_unlocked, notify=unlockedChanged)

    @Slot(result=bool)
    def is_configured(self) -> bool:
        return bool(self.ctx.security.is_configured())

    @Slot(str, str, result="QVariantMap")
    def configure(self, password: str, confirm: str) -> dict:
        return self.guarded(lambda: self._configure(password, confirm))

    def _configure(self, password: str, confirm: str) -> dict:
        self.ctx.security.configure(password, confirm)
        # Quien acaba de crear la clave acaba de demostrarla: la sesión
        # inicia DESBLOQUEADA (antes quedaba bloqueada y todos los botones
        # de catálogo/almacén seguían muertos tras el primer uso).
        self.ctx.security.unlock(password)
        return {"message": "Clave maestra creada. Modo edición activado."}

    @Slot(str, result="QVariantMap")
    def unlock(self, password: str) -> dict:
        result = self.ctx.security.unlock(password)
        self.unlockedChanged.emit()
        return {"ok": result.ok, "message": result.message,
                "wait": float(result.wait_seconds)}

    @Slot()
    def lock(self) -> None:
        self.ctx.security.reset_session()
        self.unlockedChanged.emit()

    @Slot(str, str, str, result="QVariantMap")
    def change_password(self, current: str, new: str, confirm: str) -> dict:
        result = self.ctx.security.change_password(current, new, confirm)
        return {"ok": result.ok, "message": result.message}

    @Slot(str, result="QVariantMap")
    def reset_data(self, confirm_text: str) -> dict:
        """Borra base de datos y órdenes (menú oculto Ctrl+P)."""
        if confirm_text.strip() != "BORRAR":
            return _fail("Escribe BORRAR para confirmar.")
        backup_name = ""
        try:
            backup_name = self.ctx.backup.backup_now("pre-borrar").name
        except Exception:
            pass
        from app.core.services.maintenance_service import reset_operational_data

        payload = self.guarded(lambda: reset_operational_data(self.ctx.db))
        if payload.get("ok"):
            payload["message"] = (
                "Base de datos reiniciada." + (f" Respaldo: {backup_name}"
                                               if backup_name else ""))
            for signal_name in ("salesChanged", "cashSessionChanged",
                                "movementsChanged", "lotsChanged",
                                "shoppingListChanged", "ingredientsChanged"):
                try:
                    getattr(self.ctx.bus, signal_name).emit()
                except AttributeError:
                    pass
        return payload

    @Slot(str, result="QVariantMap")
    def factory_reset(self, confirm_text: str) -> dict:
        """Restablece el software a estado de fábrica (botón «restablecer TODO»).

        Borra menú/catálogo, clientes, personal de la APK, comandas, ventas,
        inventario, compras y los datos del negocio; BORRA la clave maestra
        (edición) para dejarla «desde cero» y conserva la licencia / inicio de
        sesión para no obligar a recrear el usuario de acceso. Se hace un
        respaldo previo y se emiten las señales para que la interfaz se refresque vacía.
        """
        if confirm_text.strip() != "REINICIAR":
            return _fail("Escribe REINICIAR para confirmar.")
        backup_name = ""
        try:
            backup_name = self.ctx.backup.backup_now("pre-reset").name
        except Exception:
            pass
        from app.core.services.maintenance_service import factory_reset as do_factory_reset

        try:
            counts = do_factory_reset(self.ctx)
        except Exception as exc:
            return _fail(exc)
        # Refrescar toda la interfaz con los datos vacíos (sin dañar funciones)
        bus = self.ctx.bus
        for signal_name in ("productsChanged", "categoriesChanged",
                            "ingredientsChanged", "movementsChanged",
                            "lotsChanged", "shoppingListChanged",
                            "salesChanged", "cashSessionChanged",
                            "comandasChanged", "customersChanged",
                            "waitersChanged", "settingsChanged"):
            try:
                getattr(bus, signal_name).emit()
            except AttributeError:
                pass
        message = ("Software restablecido a su estado inicial: sin menú, "
                   "clientes, personal de la APK ni datos del negocio. La clave "
                   "maestra se borró (al reiniciar pedirá crear una nueva) y tu "
                   "inicio de sesión se conservó.")
        if backup_name:
            message += f" Respaldo previo: {backup_name}"
        return _ok(counts=counts, message=message)


# ======================================================================
# Alertas del almacén
# ======================================================================

class ComandaController(_Base):
    """Comandas de meseros: página Cocina + servidor LAN (pre-APK Android)."""

    dataChanged = Signal()
    networkCfgChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._pending = ComandasModel(self)
        self._tables = TablesModel(self)
        self._devices = DevicesModel(self)
        self._table_filter = ""
        self._counts = {"pendiente": 0, "en_preparacion": 0, "lista": 0,
                        "entregada": 0, "cancelada": 0}
        try:
            ctx.bus.comandasChanged.connect(self.refresh)
        except Exception:
            pass
        # AVISO EN VIVO: cuando un mesero envía comanda por la red, la PC
        # la registra y la manda SOLO al área de cocina automáticamente.
        server = getattr(ctx, "comanda_server", None)
        if server is not None:
            server.on_new_comanda = self._announce_new_comanda
        self.refresh()

    def _announce_new_comanda(self, info: dict) -> None:
        try:
            self.bridge.notify(
                "Cocina",
                f"Nueva comanda #{info.get('folio')} de "
                f"{info.get('table') or 'sin mesa'} "
                f"({info.get('waiter') or 'mesero'})",
                "info")
        except Exception:
            pass

    # --- modelo de la página Cocina (pendientes + en preparación + listas) ---
    @Property(QObject, constant=True)
    def open_comandas(self):
        return self._pending

    # --- mesas compartidas con la APK Android ---
    @Property(QObject, constant=True)
    def tables(self):
        return self._tables

    # --- dispositivos APK conectados (últimos 2 min) ---
    @Property(QObject, constant=True)
    def devices(self):
        return self._devices

    pendingCount = Property(int, lambda self: int(self._counts.get("pendiente", 0)),
                            notify=dataChanged)
    readyCount = Property(int, lambda self: int(self._counts.get("lista", 0)),
                          notify=dataChanged)
    preparingCount = Property(int,
                              lambda self: int(self._counts.get("en_preparacion", 0)),
                              notify=dataChanged)

    @Slot()
    def refresh(self) -> None:
        try:
            rows: list[dict] = []
            for status in ("lista", "en_preparacion", "pendiente"):
                rows.extend(self.ctx.comandas.list_comandas(status=status,
                                                            limit=60))
            if self._table_filter:
                rows = [r for r in rows
                        if (r.get("table_name") or "")
                        .lower() == self._table_filter.lower()]
            self._pending.set_rows(rows)
            self._counts = self.ctx.comandas.counts_by_status()
            try:
                self._tables.set_rows(self.ctx.comandas.list_tables())
            except Exception:
                self._tables.set_rows([])
            server = getattr(self.ctx, "comanda_server", None)
            if server is not None:
                try:
                    self._devices.set_rows(server.devices())
                except Exception:
                    self._devices.set_rows([])
        except Exception:
            self._pending.set_rows([])
        self.dataChanged.emit()
        self.networkCfgChanged.emit()

    @Slot(str)
    def set_table_filter(self, name: str) -> None:
        """Cocina/Caja ven las comandas de UNA mesa ("" = todas)."""
        self._table_filter = (name or "").strip()
        self.refresh()

    @Slot(str, int, result="QVariantMap")
    def add_table(self, name: str, seats: int) -> dict:
        payload = self.guarded(
            lambda: self.ctx.comandas.add_table(name, seats), "Mesa creada")
        self.refresh()
        return payload

    @Slot(int, result="QVariantMap")
    def remove_table(self, table_id: int) -> dict:
        payload = self.guarded(
            lambda: self.ctx.comandas.delete_table(int(table_id)), "Mesa eliminada")
        self.refresh()
        return payload

    @Slot("QVariantMap", result="QVariantMap")
    def create_comanda(self, payload: dict) -> dict:
        """Comanda manual desde el PC (prueba sin APK)."""
        def run():
            created = self.ctx.comandas.create_comanda(
                items=list(payload.get("items") or []),
                waiter=str(payload.get("waiter") or ""),
                table_name=str(payload.get("table") or ""),
                note=str(payload.get("note") or ""),
                device="PC",
                customer_id=int(payload.get("customer_id") or 0),
                waiter_id=int(payload.get("waiter_id") or 0),
            )
            return {"folio": created["folio"],
                    "message": f"Comanda #{created['folio']} enviada a cocina."}
        return self.guarded(run)

    @Slot(int, str, result="QVariantMap")
    def set_status(self, comanda_id: int, status: str) -> dict:
        labels = {"en_preparacion": "Comanda en preparación",
                  "lista": "Comanda lista para servir",
                  "entregada": "Comanda entregada",
                  "cancelada": "Comanda cancelada",
                  "pendiente": "Comanda marcada pendiente"}

        def run():
            updated = self.ctx.comandas.set_status(int(comanda_id), status)
            return {"folio": updated["folio"],
                    "message": f"{labels.get(status, 'Comanda')} "
                               f"#{updated['folio']}."}

        return self.guarded(run)

    def _network_cfg(self) -> dict:
        server = getattr(self.ctx, "comanda_server", None)
        confirmed = str(getattr(server, "confirmed_ip", "") or "")
        try:
            from app.core.network.comanda_server import best_lan_ip

            # UNA sola IP: la que ya usó una APK o la de la red principal
            # (antes se listaban todos los adaptadores, incluso virtuales).
            ip = best_lan_ip(confirmed)
        except Exception:
            ip = "127.0.0.1"
        return {
            "ip": ip,
            "ips": [ip],
            "ip_confirmed": bool(confirmed) and ip == confirmed,
            "port": int(server.port) if server else 5510,
            "running": bool(server.is_running()) if server else False,
            "token": str(self.ctx.settings.get("comandas.token", "") or ""),
        }

    def _get_network_cfg(self) -> dict:
        return self._network_cfg()

    networkCfg = Property("QVariantMap", _get_network_cfg,
                          notify=networkCfgChanged)

    @Slot(result="QVariantMap")
    def network_config(self) -> dict:
        """Config de red para Ajustes → Cocina / Red."""
        return _ok(**self._network_cfg())

    @Slot(result="QVariantMap")
    def restart_server(self) -> dict:
        """Aplica cambios de puerto/PIN reiniciando el servidor LAN."""
        server = getattr(self.ctx, "comanda_server", None)
        if server is None:
            return _fail("Servidor de comandas no disponible")

        def run():
            server.stop()
            started = server.start() if server.enabled else False
            if not server.enabled:
                return {"message": "Servidor de comandas desactivado."}
            if started:
                return {"message": f"Servidor de comandas activo en el puerto "
                                   f"{server.port}."}
            return {"message": f"No se pudo abrir el puerto {server.port} "
                               "(¿otro proceso lo usa?)."}

        payload = self.guarded(run)
        self.networkCfgChanged.emit()
        self.dataChanged.emit()
        return payload


class WaitersController(_Base):
    """Personal del restaurante (Ajustes → Personal): meseros y cocina.

    Cada usuario se crea desde la PC con nombre + PIN (4–6 dígitos) y rol;
    la APK inicia sesión con esas credenciales: los meseros envían comandas
    y cocina recibe/avanza las órdenes. Las ventas guardan QUIÉN atendió.
    """

    listChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._waiters = WaitersModel(self)
        try:
            ctx.bus.waitersChanged.connect(self.refresh)
        except Exception:
            pass
        self.refresh()

    def _get_waiters(self) -> QObject:
        return self._waiters

    waiters = Property(QObject, _get_waiters, notify=listChanged)

    @Slot()
    def refresh(self) -> None:
        service = getattr(self.ctx, "waiters", None)
        rows = []
        if service is not None:
            for w in service.list_waiters():
                role = str(w.get("role") or "mesero")
                rows.append({
                    "id": int(w["id"]),
                    "name": str(w["name"]),
                    "role": role,
                    "roleLabel": "Cocina" if role == "cocina" else "Mesero",
                    "active": int(w.get("active") or 0),
                    "has_pin": bool(w.get("has_pin")),
                    "label": w["name"] + (" (sin acceso — inactivo)"
                                          if not int(w.get("active") or 0)
                                          else ""),
                })
        self._waiters.set_rows(rows)
        self.listChanged.emit()

    @Slot(str, str, str, result="QVariantMap")
    def add_waiter(self, name: str, pin: str = "", role: str = "mesero") -> dict:
        service = getattr(self.ctx, "waiters", None)
        if service is None:
            return _fail("Personal no disponible")
        try:
            waiter = service.add_waiter(name, pin, role)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        role_label = "Cocina" if waiter.get("role") == "cocina" else "Mesero"
        return _ok(waiter=waiter,
                   message=f"{role_label} «{waiter['name']}» registrado.")

    @Slot(int, str, str, result="QVariantMap")
    def rename_waiter(self, waiter_id: int, name: str,
                      role: str = "") -> dict:
        service = getattr(self.ctx, "waiters", None)
        if service is None:
            return _fail("Personal no disponible")
        try:
            waiter = service.set_waiter(waiter_id, name=name,
                                        role=role or None)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(waiter=waiter, message="Datos actualizados.")

    @Slot(int, bool, result="QVariantMap")
    def set_active(self, waiter_id: int, active: bool) -> dict:
        service = getattr(self.ctx, "waiters", None)
        if service is None:
            return _fail("Personal no disponible")
        try:
            waiter = service.set_waiter(waiter_id, active=active)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(waiter=waiter,
                   message=f"Mesero «{waiter['name']}» "
                           f"{'activado' if active else 'desactivado'}.")

    @Slot(int, result="QVariantMap")
    def delete_waiter(self, waiter_id: int) -> dict:
        """Elimina al personal PERMANENTEMENTE (pedirá confirmación en UI)."""
        service = getattr(self.ctx, "waiters", None)
        if service is None:
            return _fail("Personal no disponible")
        try:
            waiter = service.delete_waiter(waiter_id)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        role_label = "Cocina" if waiter.get("role") == "cocina" else "Mesero"
        deleted = int(waiter.get("history_deleted") or 0)
        message = f"{role_label} «{waiter['name']}» eliminado"
        if deleted:
            message += (f" junto con su historial ({deleted} "
                        f"comanda{'s' if deleted != 1 else ''}).")
        else:
            message += " (no tenía historial de comandas)."
        return _ok(waiter=waiter, history_deleted=deleted, message=message)

    @Slot(int, result=int)
    def history_count(self, waiter_id: int) -> int:
        """Comandas que se borrarán junto con el usuario (para confirmar)."""
        service = getattr(self.ctx, "waiters", None)
        if service is None:
            return 0
        try:
            return int(service.history_count(int(waiter_id)))
        except Exception:
            return 0

    @Slot(int, str, result="QVariantMap")
    def set_pin(self, waiter_id: int, pin: str) -> dict:
        service = getattr(self.ctx, "waiters", None)
        if service is None:
            return _fail("Personal no disponible")
        try:
            waiter = service.set_pin(waiter_id, pin)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(waiter=waiter,
                   message="PIN del mesero actualizado "
                           "(4–6 dígitos).")

    @Slot(int, result="QVariantMap")
    def waiter_at(self, index: int) -> dict:
        if 0 <= int(index) < self._waiters.rowCount():
            row = self._waiters.rows[int(index)]
            return _ok(id=int(row["id"]), name=row["name"],
                       role=str(row.get("role") or "mesero"),
                       has_pin=bool(row["has_pin"]))
        return _ok(id=0, name="", role="mesero", has_pin=False)


class CustomersController(_Base):
    """Clientes y puntos de fidelidad (1 punto por cada $100 = $1).

    Los clientes se registran en automático al crear una comanda o al
    cobrar; cada compra suma puntos y el ticket los imprime. La opción se
    enciende/apaga en Ajustes → Seguridad.
    """

    listChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._customers = CustomersModel(self)
        try:
            ctx.bus.customersChanged.connect(self.refresh)
        except Exception:
            pass
        self.refresh()

    def _get_customers(self) -> QObject:
        return self._customers

    customers = Property(QObject, _get_customers, notify=listChanged)

    def _get_enabled(self) -> bool:
        try:
            return bool(self.ctx.settings.get("loyalty.enabled", False))
        except Exception:
            return False

    enabled = Property(bool, _get_enabled, notify=listChanged)

    @Slot(str)
    def refresh(self, search: str = "") -> None:
        service = getattr(self.ctx, "customers", None)
        rows = []
        if service is not None:
            for r in service.list_customers(search=search):
                label = r["name"]
                if r.get("phone"):
                    label += f" ({r['phone']})"
                label += f" — {int(r['points'] or 0)} pts"
                rows.append({
                    "id": int(r["id"]), "name": r["name"],
                    "phone": str(r.get("phone") or ""),
                    "points": int(r["points"] or 0),
                    "active": int(r.get("active") or 0),
                    "visits": int(r.get("visits") or 0),
                    "notes": str(r.get("notes") or ""),
                    "label": label})
        self._customers.set_rows(rows)
        self.listChanged.emit()

    @Slot(str, str, result="QVariantMap")
    def register(self, name: str, phone: str, notes: str = "") -> dict:
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return _fail("Clientes no disponibles")
        try:
            customer = service.register(name, phone, notes)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(customer=customer,
                   message=f"Cliente «{customer['name']}» registrado "
                           f"({int(customer['points'] or 0)} pts).")

    @Slot(int, str, str, str, result="QVariantMap")
    def update_customer(self, customer_id: int, name: str, phone: str,
                       notes: str) -> dict:
        """Actualiza los datos de un cliente existente (alta/edición)."""
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return _fail("Clientes no disponibles")
        try:
            customer = service.update_customer(int(customer_id), name, phone,
                                              notes)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(customer=customer,
                   message=f"Cliente «{customer['name']}» actualizado.")

    @Slot(int, result="QVariantMap")
    def delete_customer(self, customer_id: int) -> dict:
        """Elimina un cliente (la UI pide confirmación antes)."""
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return _fail("Clientes no disponibles")
        try:
            customer = service.delete_customer(int(customer_id))
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(customer=customer,
                   message=f"Cliente «{customer.get('name', '')}» eliminado.")

    @Slot(int, int, str, result="QVariantMap")
    def adjust_points(self, customer_id: int, delta: int,
                     concept: str) -> dict:
        """Suma/resta puntos manualmente (admin) y registra el movimiento."""
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return _fail("Clientes no disponibles")
        try:
            customer = service.adjust_points(int(customer_id), int(delta),
                                            concept)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(customer=customer, message="Puntos actualizados.")

    @Slot(int, result="QVariantMap")
    def get_customer(self, customer_id: int) -> dict:
        """Datos completos de un cliente (edición en el diálogo)."""
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return _fail("Clientes no disponibles")
        try:
            c = service.get_customer(int(customer_id))
        except Exception as exc:
            return _fail(exc)
        return _ok(id=int(c["id"]), name=c["name"],
                   phone=str(c.get("phone") or ""),
                   notes=str(c.get("notes") or ""),
                   points=int(c.get("points") or 0),
                   visits=int(c.get("visits") or 0),
                   active=int(c.get("active") or 0))

    @Slot(int, result="QVariantMap")
    def customer_at(self, index: int) -> dict:
        """Cliente del modelo por índice (para el combo de comanda/cobro)."""
        if 0 <= int(index) < self._customers.rowCount():
            row = self._customers.rows[int(index)]
            return _ok(id=int(row["id"]), name=row["name"],
                       phone=row["phone"], points=int(row["points"]),
                       notes=row.get("notes", ""))
        return _ok(id=0, name="", phone="", points=0, notes="")

    @Slot(int, bool, result="QVariantMap")
    def set_active(self, customer_id: int, active: bool) -> dict:
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return _fail("Clientes no disponibles")
        try:
            customer = service.set_active(customer_id, active)
        except Exception as exc:
            return _fail(exc)
        self.refresh()
        return _ok(customer=customer,
                   message=f"Cliente «{customer['name']}» "
                           f"{'activado' if active else 'desactivado'}.")

    @Slot(int, result="QVariantList")
    def points_history(self, customer_id: int) -> list:
        service = getattr(self.ctx, "customers", None)
        if service is None:
            return []
        rows = service.points_history(customer_id)
        return [{"delta": int(r["delta"]), "balance": int(r["balance"]),
                 "concept": r.get("concept", ""),
                 "created_at": r.get("created_at", ""),
                 "sale_folio": r.get("sale_folio") or 0} for r in rows]


class LicensingController(_Base):
    """Inicio de sesión local SIN internet + licencia por HWID.

    - El arranque pide usuario/clave (del negocio o del desarrollador).
    - SOLO la sesión del usuario MAESTRO del desarrollador habilita
      Ctrl+M (cambiar usuario/clave del negocio para esta PC).
    - Si el software se copia a otra PC, las credenciales del negocio se
      descartan y vuelven las del desarrollador (nato/1208).
    """

    masterChanged = Signal()
    loggedChanged = Signal()
    loginAccepted = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._logged = False

    def _get_master(self) -> bool:
        licensing = getattr(self.ctx, "licensing", None)
        return bool(licensing and licensing.session_is_master)

    isMaster = Property(bool, _get_master, notify=masterChanged)

    def _get_logged(self) -> bool:
        return self._logged

    logged = Property(bool, _get_logged, notify=loggedChanged)

    def _get_username(self) -> str:
        licensing = getattr(self.ctx, "licensing", None)
        return licensing.session_user if licensing else ""

    sessionUser = Property(str, _get_username, notify=loggedChanged)

    @Slot(str, str, result="QVariantMap")
    def login(self, username: str, password: str) -> dict:
        licensing = getattr(self.ctx, "licensing", None)
        if licensing is None:
            return _fail("Licencia no disponible")
        payload = licensing.verify_login(username, password)
        self._logged = bool(payload.get("ok"))
        self.loggedChanged.emit()
        self.masterChanged.emit()
        if self._logged:
            self.loginAccepted.emit()
        return payload

    @Slot(result="QVariantMap")
    def license_info(self) -> dict:
        """Datos visibles en login y Acerca de (nada sensible)."""
        licensing = getattr(self.ctx, "licensing", None)
        from app.core.licensing import hwid_short  # noqa: PLC0415

        return _ok(
            username=licensing.store.username() if licensing else "",
            is_master=licensing.session_is_master if licensing else False,
            hwid=hwid_short())

    @Slot(str, str, str, result="QVariantMap")
    def set_business_credentials(self, username: str, password: str,
                                 confirm: str) -> dict:
        """Ctrl+M — SOLO maestro: usuario/clave que usará el negocio."""
        licensing = getattr(self.ctx, "licensing", None)
        if licensing is None:
            return _fail("Licencia no disponible")
        return licensing.set_business_credentials(username, password, confirm)


class AlertsController(_Base):
    alertsChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._model = AlertsModel(self)
        self._count = 0
        self._summary = ""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.collect)
        interval = max(1, int(ctx.settings.get(
            "inventory.alert_interval_min", 30) or 30))
        self._timer.start(interval * 60 * 1000)
        self.collect()

    def _get_count(self) -> int:
        return self._count

    count = Property(int, _get_count, notify=alertsChanged)

    def _get_summary(self) -> str:
        return self._summary

    summaryText = Property(str, _get_summary, notify=alertsChanged)

    @Property(QObject, constant=True)
    def items(self):
        return self._model

    @Slot()
    def collect(self) -> None:
        try:
            alerts = self.ctx.alerts.collect()
        except Exception:
            alerts = []
        self._model.set_rows(alerts)
        self._count = len(alerts)
        try:
            self._summary = self.ctx.alerts.summary(alerts) if alerts else ""
        except Exception:
            self._summary = ""
        self.alertsChanged.emit()

    @Slot("QVariantMap")
    def snooze(self, alert: dict) -> None:
        self.ctx.alerts.snooze(alert)
        self.collect()

    @Slot("QVariantMap")
    def dismiss(self, alert: dict) -> None:
        self.ctx.alerts.dismiss(alert)
        self.collect()


# ======================================================================
# Puente raíz y registro en el motor QML
# ======================================================================

class UiBridge(_Base):
    """Utilidades generales y notificaciones para QML."""

    toast = Signal(str, str, str)      # title, message, kind
    languageChanged = Signal()
    businessNameChanged = Signal()
    logoUrlChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        try:
            ctx.bus.settingsChanged.connect(self._refresh_branding)
        except Exception:
            pass

    def _refresh_branding(self) -> None:
        self.businessNameChanged.emit()
        self.logoUrlChanged.emit()

    # --- Branding (logo y nombre en la barra principal) -----------------

    @Property(str, notify=businessNameChanged)
    def businessName(self) -> str:
        try:
            return str(self.ctx.settings.get("restaurant.name", "") or "")
        except Exception:
            return ""

    @Property(str, notify=logoUrlChanged)
    def logoUrl(self) -> str:
        """Logo mostrado en la barra principal: personalizado o el de fábrica."""
        from app.core.paths import logo_asset_path, resolve_portable

        try:
            stored = str(self.ctx.settings.get("restaurant.logo_path", "") or "")
            if stored:
                resolved = resolve_portable(stored)
                if resolved.exists():
                    return "file:///" + str(resolved).replace("\\", "/").lstrip("/")
        except Exception:
            pass
        try:
            asset = logo_asset_path()
            if asset.exists():
                return "file:///" + str(asset).replace("\\", "/").lstrip("/")
        except Exception:
            pass
        return ""

    @Slot(str, result="QVariantMap")
    def set_logo(self, source: str) -> dict:
        """Elige el logo del negocio (ruta local o file:// de un FileDialog)."""
        return self.guarded(lambda: self._set_logo(source))

    def _set_logo(self, source: str) -> dict:
        import shutil
        from pathlib import Path

        from PySide6.QtCore import QUrl

        from app.core.paths import images_dir, resolve_portable

        src = str(source or "")
        if src.startswith("file:"):
            src = QUrl(src).toLocalFile()
        path = Path(src)
        if not path.is_absolute():
            path = resolve_portable(src)
        if not path.exists():
            return {"ok": False, "message": f"No existe el archivo {src}"}
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp",
                                       ".webp", ".ico"}:
            return {"ok": False,
                    "message": "Formato no soportado (usa PNG, JPG, BMP, WEBP o ICO)."}
        images_dir().mkdir(parents=True, exist_ok=True)
        dest = images_dir() / f"logo_negocio{path.suffix.lower()}"
        shutil.copyfile(path, dest)
        self.ctx.settings.set("restaurant.logo_path", str(dest))
        self._refresh_branding()
        return {"ok": True, "message": f"Logo actualizado ({dest.name})."}

    @Slot(result="QVariantMap")
    def clear_logo(self) -> dict:
        """Quita el logo personalizado (vuelve al logo de fábrica)."""
        return self.guarded(self._clear_logo)

    def _clear_logo(self) -> dict:
        self.ctx.settings.set("restaurant.logo_path", "")
        self._refresh_branding()
        return {"ok": True, "message": "Logo restablecido al de fábrica."}

    @Slot(result=str)
    def app_name(self) -> str:
        from app.version import APP_NAME

        return APP_NAME

    navigateTo = Signal(int)

    @Slot(int)
    def navigate(self, page: int) -> None:
        self.navigateTo.emit(int(page))

    @Slot(result=str)
    def app_version(self) -> str:
        from app.version import APP_VERSION

        return APP_VERSION

    @Slot(result=str)
    def today(self) -> str:
        return date.today().isoformat()

    @Slot(result=str)
    def days_ago(self) -> str:
        return (date.today() - timedelta(days=7)).isoformat()

    @Slot(str, str, str)
    def notify(self, title: str, message: str, kind: str) -> None:
        self.toast.emit(title, message, kind or "info")

    @Slot(str)
    def open_path(self, path: str) -> None:
        try:
            QGuiApplication.openUrlExternally(path)
        except Exception:
            pass

    @Slot(str, result=str)
    def file_url(self, path: str) -> str:
        """Ruta de imagen (portable) → URL file:// para QML Image."""
        from app.core.network.menu_sync import resolve_image
        from app.core.paths import resolve_portable

        if not path:
            return ""
        # Productos antiguos guardaron la URL del selector (file:///…)
        resolved = resolve_image(path) if str(path).startswith("file:") \
            else resolve_portable(path)
        if resolved is None or not resolved.exists():
            return ""
        return "file:///" + str(resolved).replace("\\", "/").lstrip("/")


class Bridge(_Base):
    """Contenedor con referencias vivas (evita GC) y registro en el motor."""

    def __init__(self, ctx, engine):
        super().__init__(ctx)
        # Todos los controladores emparentados al puente: vivos mientras
        # el puente exista (sin depender del GC de Python).
        self.bridge = UiBridge(ctx, self)
        self.theme = ThemeController(ctx, self)
        self.pos = PosController(ctx, self)
        self.catalog = CatalogController(ctx, self)
        self.inventory = InventoryController(ctx, self)
        self.stats = StatsController(ctx, self)
        self.settings = SettingsController(ctx, self)
        self.security = SecurityController(ctx, self)
        self.alerts = AlertsController(ctx, self)
        self.comandas = ComandaController(ctx, self)
        self.licensing = LicensingController(ctx, self)
        self.clients = CustomersController(ctx, self)
        self.waiters = WaitersController(ctx, self)
        # El branding (nombre/logo en la barra principal) se refresca con
        # cualquier cambio de ajustes hecho desde QML.
        self.settings.settingsChanged.connect(self.bridge._refresh_branding)
        self._all = [
            self.bridge, self.theme, self.pos, self.catalog, self.inventory,
            self.stats, self.settings, self.security, self.alerts,
            self.comandas, self.licensing, self.clients, self.waiters,
        ]
        self._connect_bus()
        self._register(engine)

    def _connect_bus(self) -> None:
        bus: SignalBus = self.ctx.bus
        bus.productsChanged.connect(self.pos.refresh_products)
        bus.productsChanged.connect(self.catalog.refresh)
        bus.categoriesChanged.connect(self.catalog.refresh)
        bus.ingredientsChanged.connect(self.inventory.refresh)
        bus.movementsChanged.connect(self.inventory.refresh_movements)
        bus.lotsChanged.connect(self.inventory.refresh_lots)
        bus.shoppingListChanged.connect(self.inventory.refresh_lists)
        bus.salesChanged.connect(self.pos.refresh_history)
        bus.salesChanged.connect(self.inventory.refresh)
        bus.cashSessionChanged.connect(self.pos.refresh_cash)
        bus.settingsChanged.connect(self.pos.refresh_cash)

    def _register(self, engine) -> None:
        context = engine.rootContext()
        context.setContextProperty("Bridge", self.bridge)
        context.setContextProperty("T", self.theme)
        context.setContextProperty("Pos", self.pos)
        context.setContextProperty("Catalog", self.catalog)
        context.setContextProperty("Inventory", self.inventory)
        context.setContextProperty("Stats", self.stats)
        context.setContextProperty("SettingsCtl", self.settings)
        context.setContextProperty("Security", self.security)
        context.setContextProperty("Alerts", self.alerts)
        context.setContextProperty("Comandas", self.comandas)
        context.setContextProperty("License", self.licensing)
        context.setContextProperty("Clients", self.clients)
        context.setContextProperty("Waiters", self.waiters)


def install(ctx, engine) -> Bridge:
    """Crea el puente y lo registra en el motor QML dado."""
    return Bridge(ctx, engine)
