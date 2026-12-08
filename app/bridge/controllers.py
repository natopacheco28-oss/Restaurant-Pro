"""Controladores Qt (QObject) que exponen los servicios a QML.

Cada controlador envuelve un servicio existente — la lógica de negocio
permanece en `app/core/services` (probada con pytest) — y ofrece Slots,
Properties y Signals para la interfaz QML.
"""
from __future__ import annotations

import json
import os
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


def modifiers_text(modifiers_json) -> str:
    """Instantánea JSON → «Tamaño: Familiar · Salsa: Pesto» (para UI/cocina)."""
    if not modifiers_json:
        return ""
    if isinstance(modifiers_json, list):
        data = modifiers_json
    else:
        try:
            data = json.loads(modifiers_json)
        except Exception:
            return ""
    parts = []
    for mod in data or []:
        if not isinstance(mod, dict):
            continue
        group = str(mod.get("group") or "").strip()
        option = str(mod.get("option") or "").strip()
        try:
            qty = int(mod.get("qty") or 1)
        except (TypeError, ValueError):
            qty = 1
        suffix = f" ×{qty}" if qty > 1 else ""
        if group and option:
            parts.append(f"{group}: {option}{suffix}")
        elif option:
            parts.append(f"{option}{suffix}")
    return " · ".join(parts)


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

        amount = float(value or 0)
        currency = self.ctx.settings.get("ticket.currency", "$")
        # En pantalla los negativos van con signo delante: −$1,234.50
        if amount < 0 and round(amount, 2) != 0:
            return "−" + money(-amount, currency)
        return money(amount, currency)


# ======================================================================
# Tema — CLEAN MINIMAL UI (paleta clara ÚNICA, sin modo oscuro)
# ======================================================================

# Paleta obligatoria de Restaurant Pro. Es la fuente única de colores de la
# interfaz QML (contexto «T»). No hay tema oscuro ni selector de temas.
LIGHT = {
    # base
    "white": "#FFFFFF", "bg": "#F7F8FA", "surface": "#FFFFFF",
    "border": "#E2E8F0", "borderStrong": "#CBD5E1",
    # texto
    "text": "#1E293B", "textSec": "#64748B", "textMuted": "#94A3B8",
    "navText": "#475569",
    # marca
    "accent": "#2563EB", "accentHover": "#1D4ED8", "accentPressed": "#1E40AF",
    "secondary": "#3B82F6",
    # estados de interacción
    "hover": "#F1F5F9", "subtle": "#F8FAFC", "selected": "#EFF6FF",
    "pressed": "#E2E8F0",
    # semánticos
    "success": "#16A34A", "warning": "#F59E0B", "danger": "#DC2626",
    "successBg": "#F0FDF4", "warningBg": "#FFFBEB", "dangerBg": "#FEF2F2",
    "infoBg": "#EFF6FF",
    # texto legible sobre fondos claros (contraste AA)
    "successText": "#15803D", "warningText": "#B45309",
    "dangerText": "#B91C1C",
    # deshabilitado / campos / superposición
    "disabledBg": "#F1F5F9", "disabledText": "#94A3B8",
    "rowAlt": "#F8FAFC", "fieldBg": "#FFFFFF",
    "overlay": "#730F172A", "shadow": "#140F172A",
    # compatibilidad: la barra superior ahora es blanca
    "topbar": "#FFFFFF", "topbarText": "#1E293B",
}


class ThemeController(_Base):
    """Paleta clara única (CLEAN MINIMAL UI). No existe modo oscuro.

    `isDark` y `set_theme` se conservan solo por compatibilidad con código
    o ajustes antiguos: siempre es tema claro.
    """

    themeChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        # Ajustes antiguos con "dark" se normalizan a claro
        try:
            if str(ctx.settings.get("ui.theme", "light")) != "light":
                ctx.settings.set("ui.theme", "light")
        except Exception:
            pass

    def _get(self, key: str) -> str:
        return LIGHT.get(key, "")

    @staticmethod
    def _prop(name: str, notify):
        def getter(self):
            return self._get(name)
        return Property(str, getter, notify=notify)

    isDark = Property(bool, lambda self: False, notify=themeChanged)
    white = _prop("white", themeChanged)
    bg = _prop("bg", themeChanged)
    surface = _prop("surface", themeChanged)
    border = _prop("border", themeChanged)
    borderStrong = _prop("borderStrong", themeChanged)
    text = _prop("text", themeChanged)
    textSec = _prop("textSec", themeChanged)
    textMuted = _prop("textMuted", themeChanged)
    navText = _prop("navText", themeChanged)
    accent = _prop("accent", themeChanged)
    accentHover = _prop("accentHover", themeChanged)
    accentPressed = _prop("accentPressed", themeChanged)
    secondary = _prop("secondary", themeChanged)
    hover = _prop("hover", themeChanged)
    subtle = _prop("subtle", themeChanged)
    selected = _prop("selected", themeChanged)
    pressed = _prop("pressed", themeChanged)
    success = _prop("success", themeChanged)
    warning = _prop("warning", themeChanged)
    danger = _prop("danger", themeChanged)
    successBg = _prop("successBg", themeChanged)
    warningBg = _prop("warningBg", themeChanged)
    dangerBg = _prop("dangerBg", themeChanged)
    infoBg = _prop("infoBg", themeChanged)
    successText = _prop("successText", themeChanged)
    warningText = _prop("warningText", themeChanged)
    dangerText = _prop("dangerText", themeChanged)
    disabledBg = _prop("disabledBg", themeChanged)
    disabledText = _prop("disabledText", themeChanged)
    rowAlt = _prop("rowAlt", themeChanged)
    fieldBg = _prop("fieldBg", themeChanged)
    overlay = _prop("overlay", themeChanged)
    shadow = _prop("shadow", themeChanged)
    topbar = _prop("topbar", themeChanged)
    topbarText = _prop("topbarText", themeChanged)

    # --- slots (compatibilidad) -----------------------------------------
    @Slot(str)
    def set_theme(self, theme: str) -> None:
        """Sin efecto: la interfaz es exclusivamente clara."""
        return None

    @Slot(result=str)
    def current_theme(self) -> str:
        return "light"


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
        self._cart_images: dict = {}   # product_id → foto (solo para mostrar)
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
    def paymentMethods(self):
        return self._payment_methods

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
        try:
            tax_rate = float(self.ctx.settings.get("ticket.tax_rate", 0) or 0)
        except (TypeError, ValueError):
            tax_rate = 0.0
        units = sum(float(i["quantity"]) for i in self._cart_data)
        return {"subtotal": subtotal, "count": len(self._cart_data),
                "units": units, "tax_rate": tax_rate}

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
        rows = []
        for item in self._cart_data:
            row = {k: v for k, v in item.items() if k != "_merge_key"}
            row["line_total"] = round(
                float(item["unit_price"]) * float(item["quantity"]), 2)
            row["image"] = self._cart_images.get(item.get("product_id"), "")
            rows.append(row)
        self._cart_model.set_rows(rows)
        self.cartChanged.emit()

    def _push_cart_item(self, product: dict, unit_price: float,
                        quantity: float, note: str,
                        modifiers: list) -> None:
        """Agrega o fusiona una partida (misma opción = se suman cantidades)."""
        try:
            self._cart_images[int(product["id"])] = str(product.get("image") or "")
        except (KeyError, IndexError, TypeError):
            pass
        note = (note or "").strip()
        # La clave incluye las UNIDADES: 1 fettuccine no se fusiona con 2.
        modifier_ids = tuple((m["modifier_id"], int(m.get("qty") or 1))
                             for m in modifiers)
        merge_key = (int(product["id"]), modifier_ids, note)
        for item in self._cart_data:
            if item.get("_merge_key") == merge_key:
                item["quantity"] = round(item["quantity"] + float(quantity), 3)
                self._refresh_cart()
                return
        self._cart_data.append({
            "product_id": int(product["id"]),
            "name": product["name"],
            "unit_price": round(float(unit_price), 2),
            "quantity": float(quantity),
            "note": note,
            "modifiers": list(modifiers),
            "modifiers_text": modifiers_text(modifiers),
            "_merge_key": merge_key,
        })
        self._refresh_cart()

    @Slot(int)
    def add_to_cart(self, product_id: int) -> None:
        product = self.ctx.catalog.get_product(int(product_id))
        if product is None:
            return
        self._push_cart_item(product, float(product["price"]), 1.0, "", [])

    @Slot(int, result=bool)
    def product_has_modifiers(self, product_id: int) -> bool:
        try:
            return bool(self.ctx.modifiers.product_has_modifiers(
                int(product_id)))
        except Exception:
            return False

    @Slot(int, result="QVariantMap")
    def product_modifier_options(self, product_id: int) -> dict:
        """Datos para el diálogo «Arma tu pasta» (grupos + opciones)."""
        product = self.ctx.catalog.get_product(int(product_id))
        if product is None:
            return _fail("Producto no encontrado.")
        groups = self.ctx.modifiers.groups_for_product(int(product_id))
        return _ok(
            product={"id": int(product["id"]), "name": product["name"],
                     "price": float(product["price"]),
                     "image": product.get("image") or ""},
            groups=[{
                "id": g["id"], "name": g["name"],
                "min_select": g["min_select"], "max_select": g["max_select"],
                "required": g["required"],
                "sections": [{
                    "id": s["id"], "name": s["name"],
                    "min_select": s["min_select"],
                    "max_select": s["max_select"],
                    "required": s["required"],
                    "options": [{"id": o["id"], "name": o["name"],
                                 "price_delta": o["price_delta"]}
                                for o in s["options"]],
                } for s in g.get("sections", [])],
                "options": [{"id": o["id"], "name": o["name"],
                             "price_delta": o["price_delta"]}
                            for o in g["options"]],
            } for g in groups])

    @Slot(int, "QVariant", str, result="QVariantMap")
    def add_to_cart_with_options(self, product_id: int, modifier_ids,
                                 note: str) -> dict:
        """Agrega la pasta elegida: {modifier_id: unidades} o lista de ids."""
        product = self.ctx.catalog.get_product(int(product_id))
        if product is None:
            return _fail("Producto no encontrado.")
        try:
            groups = self.ctx.modifiers.groups_for_product(int(product_id))
            snapshot = self.ctx.modifiers.validate_selection(groups,
                                                             modifier_ids)
        except Exception as exc:
            return _fail(str(exc))
        unit_price = float(product["price"]) + \
            self.ctx.modifiers.selection_total(snapshot)
        self._push_cart_item(product, unit_price, 1.0, note, snapshot)
        return _ok(message="Agregado al ticket")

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
            "modifiers": [],
            "modifiers_text": "",
            # La comanda F2 ya se envió a cocina: al cobrar no se reenvía
            "kitchen_sent": True,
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
            item = self._cart_data[row]
            item["note"] = note.strip()
            item["_merge_key"] = (
                item.get("product_id"),
                tuple(m["modifier_id"] for m in item.get("modifiers", [])),
                item["note"],
            )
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
                items=[{k: v for k, v in i.items()
                        if k not in ("kitchen_sent", "_merge_key",
                                     "modifiers_text")}
                       for i in self._cart_data],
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
            payload.setdefault("message", message)
            self.saleCompleted.emit(
                int(payload.get("folio", 0)), float(payload.get("change", 0)),
                message)
            if do_print:
                self._print_sale(payload.get("sale_id"))
        return payload

    @Property(int, notify=cartChanged)
    def pendingKitchenCount(self) -> int:
        """Partidas del ticket que aún NO se han enviado a cocina."""
        return sum(1 for i in self._cart_data if not i.get("kitchen_sent"))

    @Slot("QVariantMap", result="QVariantMap")
    def checkout_with_comanda(self, args: dict) -> dict:
        """Ventana «Cobrar»: cobra el ticket y crea la comanda para cocina.

        Orden: primero el cobro (si falla, no se envía nada a cocina) y
        después la comanda con las partidas que aún no estaban en cocina
        (las agregadas con «Comanda (F2)» ya se enviaron). La comanda lleva
        el cliente de la venta, mesero, mesa, tipo de pedido y nota, y se
        marca «Pagada · venta #folio» para que cocina/caja lo sepan.
        Si cocina falla, la venta queda cobrada y se avisa.
        """
        send = bool(args.get("send_kitchen", True))
        table = str(args.get("table") or "").strip()
        waiter = str(args.get("waiter") or "").strip()
        kitchen_note = str(args.get("kitchen_note") or args.get("note") or "").strip()
        try:
            waiter_id = int(args.get("waiter_id") or 0)
        except (TypeError, ValueError):
            waiter_id = 0
        order_type = self._order_type
        pending = [dict(i) for i in self._cart_data if not i.get("kitchen_sent")]

        payload = self.checkout(args)
        payload["comanda_folio"] = 0
        if not payload.get("ok") or not send or not pending:
            return payload
        comandas = getattr(self.ctx, "comandas", None)
        if comandas is None:
            payload["comanda_error"] = "Cocina no disponible."
            return payload
        try:
            sale = self.ctx.sales.get_sale(int(payload["sale_id"]))
            customer_id = int((sale or {}).get("customer_id") or 0)
            parts = [f"Pagada · venta #{int(payload['folio']):06d}"]
            if order_type != "mesa":
                parts.append(ORDER_TYPES.get(order_type, order_type))
            if kitchen_note:
                parts.append(kitchen_note)
            created = comandas.create_comanda(
                items=[{"product_id": i.get("product_id") or 0,
                        "name": str(i.get("name") or ""),
                        "qty": float(i.get("quantity") or 1),
                        "note": str(i.get("note") or ""),
                        "modifiers": [f"{m.get('group')}: {m.get('option')}"
                                      for m in (i.get("modifiers") or [])]}
                       for i in pending],
                waiter=waiter,
                table_name=table if order_type == "mesa" else "",
                note=" · ".join(parts),
                device="PC",
                customer_id=customer_id,
                waiter_id=waiter_id,
            )
            payload["comanda_folio"] = int(created["folio"])
            payload["message"] = (f"{payload.get('message') or 'Venta cobrada'} · "
                                  f"comanda #{created['folio']} enviada a cocina")
        except Exception as exc:  # noqa: BLE001 — la venta ya quedó cobrada
            payload["comanda_error"] = str(exc) or "Cocina no disponible."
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
            rows = self.ctx.sales.get_sale_items(int(sale_id))
            for row in rows:
                row["modifiers_text"] = modifiers_text(row.get("modifiers_json"))
            self._sale_items_model.set_rows(rows)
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
# Modificadores («Arma tu pasta» — estilo Loyverse)
# ======================================================================

class ModifiersController(_Base):
    dataChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)

    @Slot(result="QVariantList")
    def groups(self) -> list:
        """Todos los grupos con sus opciones y contadores."""
        return self.ctx.modifiers.list_groups(include_options=True)

    @Slot(int, result="QVariantList")
    def group_sections(self, group_id: int) -> list:
        """Secciones de un grupo (cada una con sus opciones)."""
        return self.ctx.modifiers.list_sections(int(group_id))

    @Slot("QVariantMap", result="QVariantMap")
    def save_section(self, args: dict) -> dict:
        section_id = int(args.get("id") or 0)
        group_id = int(args.get("group_id") or 0)
        name = str(args.get("name") or "")
        min_select = int(args.get("min_select") or 0)
        max_select = int(args.get("max_select") or 0)
        required = bool(args.get("required"))
        sort = int(args.get("sort") or 0)

        def run():
            if section_id:
                self.ctx.modifiers.update_section(
                    section_id, name, min_select, max_select, required, sort)
                return {"id": section_id}
            return {"id": self.ctx.modifiers.create_section(
                group_id, name, min_select, max_select, required, sort)}

        out = self.guarded(run, "Sección guardada")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(int, result="QVariantMap")
    def delete_section(self, section_id: int) -> dict:
        out = self.guarded(
            lambda: (self.ctx.modifiers.delete_section(int(section_id)), {}) and {},
            "Sección eliminada (las opciones quedan sin sección)")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(int, result="QVariantMap")
    def group(self, group_id: int) -> dict:
        group = self.ctx.modifiers.get_group(int(group_id))
        return _ok(group=group) if group else _fail("Grupo no encontrado.")

    @Slot("QVariantMap", result="QVariantMap")
    def save_group(self, args: dict) -> dict:
        group_id = args.get("id") or 0
        payload = {
            "name": str(args.get("name") or ""),
            "min_select": int(args.get("min_select") or 0),
            "max_select": int(args.get("max_select") or 0),
            "required": bool(args.get("required")),
            "sort": int(args.get("sort") or 0),
            "active": bool(args.get("active", True)),
        }

        def run():
            if int(group_id):
                self.ctx.modifiers.update_group(
                    int(group_id), payload["name"], payload["min_select"],
                    payload["max_select"], payload["required"],
                    payload["sort"], payload["active"])
                return {"id": int(group_id)}
            return {"id": self.ctx.modifiers.create_group(
                payload["name"], payload["min_select"], payload["max_select"],
                payload["required"], payload["sort"])}

        out = self.guarded(run, "Grupo guardado")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(int, result="QVariantMap")
    def delete_group(self, group_id: int) -> dict:
        out = self.guarded(
            lambda: (self.ctx.modifiers.delete_group(int(group_id)), {}) and {},
            "Grupo eliminado")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(int, str, float, int, int, bool, int, result="QVariantMap")
    def save_option(self, group_id: int, name: str, price_delta: float,
                    sort: int, option_id: int, available: bool,
                    section_id: int = 0) -> dict:
        # section_id = -1 → no tocar; 0 → quitar de sección; >0 → asignar
        section_arg = None if int(section_id) < 0 else int(section_id)
        out = self.guarded(
            lambda: {"id": self.ctx.modifiers.save_option(
                int(group_id), name, float(price_delta), int(sort),
                int(option_id) or None, bool(available),
                section_id=section_arg)},
            "Opción guardada")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(int, result="QVariantMap")
    def delete_option(self, option_id: int) -> dict:
        out = self.guarded(
            lambda: (self.ctx.modifiers.delete_option(int(option_id)), {}) and {},
            "Opción eliminada")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(int, result="QVariantList")
    def group_products(self, group_id: int) -> list:
        """Productos con casilla marcada si tienen vinculado el grupo."""
        return self.ctx.modifiers.products_with_link_state(int(group_id))

    @Slot(int, int, bool, result="QVariantMap")
    def set_product_link(self, product_id: int, group_id: int,
                         linked: bool) -> dict:
        out = self.guarded(
            lambda: (self.ctx.modifiers.set_group_linked(
                int(product_id), int(group_id), bool(linked)), {}) and {},
            "Vínculo actualizado")
        if out.get("ok"):
            self.dataChanged.emit()
        return out

    @Slot(result="QVariantMap")
    def seed_example(self) -> dict:
        """Crea el grupo de ejemplo «Arma tu pasta» (idempotente)."""
        out = self.guarded(self.ctx.modifiers.seed_example,
                           "Ejemplo «Arma tu pasta» listo")
        if out.get("ok"):
            self.ctx.bus.productsChanged.emit()
            self.dataChanged.emit()
        return out

    @Slot(result="QVariantMap")
    def seed_defaults(self) -> dict:
        """Carga/restaura los ejemplos por defecto (no duplica nada)."""
        out = self.guarded(lambda: self.ctx.modifiers.seed_defaults(force=True),
                           "Ejemplos cargados")
        if out.get("ok"):
            self.ctx.bus.productsChanged.emit()
            self.dataChanged.emit()
        return out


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

    def _get_point_value(self) -> float:
        from app.core.services.customer_service import loyalty_point_value  # noqa: PLC0415

        return loyalty_point_value(self.ctx.settings)

    def _get_pesos_per_point(self) -> float:
        try:
            rate = float(self.ctx.settings.get("loyalty.pesos_per_point", 100) or 100)
        except (TypeError, ValueError):
            rate = 100.0
        return rate if rate > 0 else 100.0

    loyaltyPointValue = Property(float, _get_point_value, notify=settingsChanged)
    loyaltyPesosPerPoint = Property(float, _get_pesos_per_point, notify=settingsChanged)

    @Slot(str, str, result="QVariantMap")
    def set_loyalty_rules(self, pesos_per_point: str, point_value: str) -> dict:
        """Guarda cuántos pesos dan 1 punto y cuánto vale 1 punto."""
        from app.core.services.customer_service import validate_loyalty_rules  # noqa: PLC0415

        try:
            rate, value = validate_loyalty_rules(pesos_per_point, point_value)
        except ValueError as exc:
            return _fail(exc)
        self.ctx.settings.set("loyalty.pesos_per_point", rate, save=False)
        self.ctx.settings.set("loyalty.point_value", value)
        self.settingsChanged.emit()
        try:
            self.ctx.bus.customersChanged.emit()     # refresca los valores en Clientes
        except Exception:
            pass
        return _ok(pesos_per_point=rate, point_value=value,
                   message="Puntos de fidelidad guardados.")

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
        from datetime import datetime as _dt

        rows = []
        try:
            for path in self.ctx.backup.list_backups():
                st = path.stat()
                stem = path.stem.lower()
                kind = ("Antes de restaurar" if "pre_restore" in stem
                        else "Automático" if ("auto" in stem or "cierre" in stem or "close" in stem)
                        else "Manual")
                rows.append({
                    "path": str(path), "name": path.name,
                    "size_kb": round(st.st_size / 1024, 1),
                    "modified": st.st_mtime,
                    "date": _dt.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                    "kind": kind})
        except Exception:
            pass
        self._backups.set_rows(rows)
        self.backupsChanged.emit()

    backupsChanged = Signal()

    def _get_backup_info(self) -> dict:
        rows = self._backups.rows
        try:
            folder = str(self.ctx.backup._backup_dir())
        except Exception:
            folder = ""
        return {"folder": folder, "count": len(rows),
                "keep": int(getattr(self.ctx.backup, "keep", 10) or 10),
                "last": rows[0]["date"] if rows else "",
                "total_mb": round(sum(float(r["size_kb"]) for r in rows) / 1024, 2)}

    backupInfo = Property("QVariantMap", _get_backup_info, notify=backupsChanged)

    @staticmethod
    def _local_path(path: str) -> str:
        path = str(path or "")
        if path.startswith("file:"):
            from PySide6.QtCore import QUrl

            path = QUrl(path).toLocalFile()
        return path

    @Slot(str, result="QVariantMap")
    def delete_backup(self, path: str) -> dict:
        from pathlib import Path

        def run():
            target = Path(self._local_path(path)).resolve()
            folder = Path(self.ctx.backup._backup_dir()).resolve()
            if target.parent != folder or not target.name.startswith("backup_"):
                raise ValueError("Solo se pueden eliminar respaldos de la carpeta de respaldos.")
            target.unlink()
            return {}
        payload = self.guarded(run, "Respaldo eliminado")
        self.refresh_backups()
        return payload

    @Slot(str, result="QVariantMap")
    def set_backup_dir(self, folder: str) -> dict:
        from pathlib import Path

        def run():
            local = self._local_path(folder)
            if local:
                Path(local).mkdir(parents=True, exist_ok=True)
            self.ctx.settings.set("paths.backup_dir", local)
            return {"folder": local}
        payload = self.guarded(run, "Carpeta de respaldos actualizada")
        self.refresh_backups()
        self.settingsChanged.emit()
        return payload

    @Slot(result="QVariantMap")
    def open_backup_dir(self) -> dict:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        def run():
            folder = self.ctx.backup._backup_dir()
            folder.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
            return {}
        return self.guarded(run)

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
            Path(self._local_path(path))).name}, "Respaldo restaurado (reinicie el programa)")
        self.refresh_backups()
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
    # Firewall de Windows (consulta/aplicación en segundo plano)
    firewallChanged = Signal()
    firewallPrompt = Signal("QVariantMap")     # al iniciar: pedir permiso
    firewallApplied = Signal("QVariantMap")    # resultado de aplicar
    _fwResult = Signal("QVariantMap", str)     # hilo → hilo de la interfaz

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
        self._firewall: dict = {"supported": False, "checked": False, "ok": True,
                                "busy": False, "message": ""}
        self._fw_busy = False
        self._fwResult.connect(self._on_fw_result)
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
            self._board = self._build_board()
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

    # --- tablero de mesas (página Mesas): ocupación en vivo ---
    def _build_board(self) -> list:
        """Mesas con su estado según las comandas ABIERTAS (no entregadas).

        estado: libre | ocupada (pendiente/en preparación) | lista (hay
        comandas listas para entregar). Se cuentan también comandas cuya
        mesa ya no existe en el catálogo, para no perderlas de vista.
        """
        service = self.ctx.comandas
        try:
            tables = service.list_tables()
            open_rows: list[dict] = []
            for status in ("pendiente", "en_preparacion", "lista"):
                open_rows.extend(service.list_comandas(status=status, limit=500))
        except Exception:
            return []
        by_name: dict[str, list[dict]] = {}
        for row in open_rows:
            key = str(row.get("table_name") or "").strip().lower()
            by_name.setdefault(key, []).append(row)
        board = []
        for t in tables:
            rows = by_name.pop(str(t["name"]).strip().lower(), [])
            board.append(self._board_entry(t, rows))
        for key, rows in by_name.items():
            if key:
                board.append(self._board_entry(
                    {"id": 0, "name": rows[0].get("table_name") or key, "seats": 0}, rows))
        return board

    @staticmethod
    def _board_entry(table: dict, rows: list) -> dict:
        ready = sum(1 for r in rows if r.get("status") == "lista")
        status = "libre" if not rows else ("lista" if ready else "ocupada")
        waiters = sorted({str(r.get("waiter") or "") for r in rows if r.get("waiter")})
        since = min((str(r.get("created_at") or "") for r in rows), default="")
        items = 0
        for r in rows:
            for it in r.get("items") or []:
                try:
                    items += int(float(it.get("qty") or it.get("quantity") or 1))
                except (TypeError, ValueError, AttributeError):
                    items += 1
        return {"id": int(table.get("id") or 0), "name": str(table.get("name") or ""),
                "seats": int(table.get("seats") or 0), "status": status,
                "comandas": len(rows), "ready": ready, "items": items,
                "waiters": ", ".join(waiters), "since": since[11:16],
                "folios": [int(r.get("folio") or 0) for r in rows]}

    def _get_board(self) -> list:
        return list(getattr(self, "_board", []) or [])

    tableBoard = Property("QVariantList", _get_board, notify=dataChanged)

    @Slot(int, str, int, result="QVariantMap")
    def update_table(self, table_id: int, name: str, seats: int) -> dict:
        def run():
            clean = str(name or "").strip()
            if not clean:
                raise ValueError("El nombre de la mesa no puede quedar vacío.")
            dup = self.ctx.db.one(
                "SELECT id FROM dining_tables WHERE name = ? COLLATE NOCASE AND id <> ?",
                (clean, int(table_id)))
            if dup:
                raise ValueError(f"Ya existe una mesa llamada «{clean}».")
            return {"table": self.ctx.comandas.set_table(int(table_id), clean, int(seats))}
        payload = self.guarded(run, "Mesa actualizada")
        self.refresh()
        return payload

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
        """Panel «Conexión con el teléfono»: la IP de esta PC y el puerto, para
        escribirlos a mano en la APK (no hay detección automática)."""
        server = getattr(self.ctx, "comanda_server", None)
        try:
            from app.core.network import netinfo

            found = netinfo.current()
            others = netinfo.other_addresses(found)
            error = ""
        except Exception as exc:
            found, others = [], []
            error = f"No se pudo leer la red de esta PC ({exc})."
        primary = found[0].to_dict() if found else None
        settings = self.ctx.settings
        return {
            "ip": primary["ip"] if primary else "",
            "kindLabel": primary["kindLabel"] if primary else "",
            "adapter": primary["adapter"] if primary else "",
            "ip_warning": primary["warning"] if primary else "",
            "has_network": primary is not None,
            "network_error": error,
            "ips": [a.ip for a in found],
            "addresses": ([primary] if primary else []) + [a.to_dict() for a in others],
            "port": int(server.port) if server else 5510,
            "preferred_port": int(getattr(server, "preferred_port", 0) or
                                  settings.get("comandas.port", 5510) or 5510),
            "port_notice": str(getattr(server, "port_notice", "") or ""),
            "start_error": str(getattr(server, "start_error", "") or ""),
            "other_instance": bool(getattr(server, "other_instance", False)),
            "running": bool(server.is_running()) if server else False,
            "token": str(settings.get("comandas.token", "") or ""),
        }

    # ---------------- Firewall de Windows ----------------
    # Nunca se cambia en silencio: el usuario lo pide (botón o aviso al
    # iniciar) y Windows muestra su aviso de administrador (UAC).
    def _fw_target(self) -> tuple[int, str]:
        cfg = self._network_cfg()
        return int(cfg.get("port") or 5510), str(cfg.get("ip") or "")

    def _get_firewall(self) -> dict:
        from app.core.network import firewall as fw

        data = dict(self._firewall, busy=self._fw_busy,
                    supported=fw.is_windows() or bool(self._firewall.get("supported")),
                    prompt=bool(self.ctx.settings.get("comandas.firewall_prompt", True)))
        return data

    firewall = Property("QVariantMap", _get_firewall, notify=firewallChanged)

    def _on_fw_result(self, result: dict, kind: str) -> None:
        self._fw_busy = False
        if kind == "apply":
            self.firewallApplied.emit(dict(result))
            self.firewallChanged.emit()
            self.check_firewall()               # confirmar el estado real
            return
        self._firewall = dict(result)
        self.firewallChanged.emit()
        if kind == "startup" and result.get("checked") and not result.get("ok"):
            self.firewallPrompt.emit(dict(result))

    def _fw_start(self, fn, kind: str) -> bool:
        from app.core.network import firewall as fw

        if self._fw_busy:
            return False
        self._fw_busy = True
        self.firewallChanged.emit()
        fw.run_async(fn, lambda result: self._fwResult.emit(dict(result), kind))
        return True

    @Slot()
    def check_firewall(self) -> None:
        """Consulta (sin administrador) si las reglas están bien."""
        from app.core.network import firewall as fw

        port, ip = self._fw_target()
        self._fw_start(lambda: fw.check_status(port, ip), "check")

    @Slot()
    def startup_firewall_check(self) -> None:
        """Al iniciar (solo Windows): si faltan reglas, pedir permiso."""
        from app.core.network import firewall as fw

        server = getattr(self.ctx, "comanda_server", None)
        if (not fw.is_windows() or server is None or not server.is_running()
                or not self.ctx.settings.get("comandas.firewall_prompt", True)
                or os.environ.get("RESTPRO_SMOKE")):
            return
        port, ip = self._fw_target()
        self._fw_start(lambda: fw.check_status(port, ip), "startup")

    @Slot(bool, result="QVariantMap")
    def apply_firewall(self, make_private: bool = False) -> dict:
        """Crea las reglas (Windows pedirá permiso de administrador)."""
        from app.core.network import firewall as fw

        if not fw.is_windows():
            return _fail("El firewall solo se configura en Windows.")
        port, ip = self._fw_target()
        category = str(self._firewall.get("category") or "")
        if not self._fw_start(lambda: fw.apply_rules(port, ip, bool(make_private),
                                                     category=category), "apply"):
            return _fail("Ya se está configurando el firewall.")
        return _ok(message="Acepta el aviso de Windows para continuar…")

    @Slot(result="QVariantMap")
    def make_network_private(self) -> dict:
        """Marca la red actual como «Privada» (el usuario ya confirmó; Windows
        pedirá permiso de administrador). Nunca desactiva el firewall."""
        from app.core.network import firewall as fw

        if not fw.is_windows():
            return _fail("Solo disponible en Windows.")
        _port, ip = self._fw_target()
        if not ip:
            return _fail("Esta PC no está conectada al WiFi o cable del restaurante.")
        if not self._fw_start(lambda: fw.set_network_private(ip), "apply"):
            return _fail("Ya se está configurando el firewall.")
        return _ok(message="Acepta el aviso de Windows para continuar…")

    @Slot(bool)
    def set_firewall_prompt(self, enabled: bool) -> None:
        self.ctx.settings.set("comandas.firewall_prompt", bool(enabled))
        self.firewallChanged.emit()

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
                if getattr(server, "port_notice", ""):
                    return {"message": server.port_notice}
                return {"message": f"Servidor de comandas activo en el puerto "
                                   f"{server.port}."}
            raise RuntimeError(getattr(server, "start_error", "") or
                               f"No se pudo abrir el puerto {server.port}.")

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
        perf = self._performance()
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
                    "estado": "Activo" if int(w.get("active") or 0) else "Inactivo",
                    "pinLabel": "Con PIN" if w.get("has_pin") else "Sin PIN",
                    **perf.get(str(w["name"]).strip().lower(),
                               {"sales_month": 0.0, "tickets_month": 0,
                                "comandas_month": 0}),
                })
        self._waiters.set_rows(rows)
        self.listChanged.emit()

    def _performance(self) -> dict:
        """Ventas cobradas y comandas del MES por nombre de usuario."""
        db = getattr(self.ctx, "db", None)
        if db is None:
            return {}
        start = date.today().replace(day=1).isoformat()
        out: dict = {}
        try:
            for r in db.query(
                    "SELECT lower(trim(waiter)) AS k, COUNT(*) AS n, COALESCE(SUM(total), 0) AS t"
                    " FROM sales WHERE COALESCE(waiter, '') <> '' AND date(datetime) >= date(?)"
                    " GROUP BY k", (start,)):
                out.setdefault(r["k"], {"sales_month": 0.0, "tickets_month": 0, "comandas_month": 0})
                out[r["k"]].update(sales_month=round(float(r["t"] or 0), 2), tickets_month=int(r["n"] or 0))
            for r in db.query(
                    "SELECT lower(trim(waiter)) AS k, COUNT(*) AS n FROM comandas"
                    " WHERE COALESCE(waiter, '') <> '' AND date(created_at) >= date(?)"
                    " GROUP BY k", (start,)):
                out.setdefault(r["k"], {"sales_month": 0.0, "tickets_month": 0, "comandas_month": 0})
                out[r["k"]]["comandas_month"] = int(r["n"] or 0)
        except Exception:
            return {}
        return out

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
    """Clientes y puntos de fidelidad (reglas en Ajustes → Seguridad).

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

    def _get_point_value(self) -> float:
        from app.core.services.customer_service import loyalty_point_value  # noqa: PLC0415

        return loyalty_point_value(self.ctx.settings)

    # cuánto vale 1 punto en pesos (se relee en cada refresh de la lista)
    pointValue = Property(float, _get_point_value, notify=listChanged)

    @Slot(int, result=str)
    def points_money(self, points: int) -> str:
        """Valor en pesos de un saldo de puntos, ya formateado ($1,234.50)."""
        from app.core.services.customer_service import loyalty_point_value  # noqa: PLC0415
        from app.printing.ticket_builder import money  # noqa: PLC0415

        return money(int(points or 0) * loyalty_point_value(self.ctx.settings))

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

    def _finish_login(self, payload: dict, remember: bool) -> dict:
        """Aplica la casilla «Recordar» tras un intento de login."""
        licensing = getattr(self.ctx, "licensing", None)
        payload = dict(payload)
        payload["remembered"] = False
        payload["remember_notice"] = ""
        if not payload.get("ok") or licensing is None:
            return payload
        if remember:
            rem = licensing.remember_session()
            payload["remembered"] = bool(rem.get("remembered"))
            if not rem.get("remembered"):
                payload["remember_notice"] = rem.get("message", "")
        else:
            licensing.forget_session()
        return payload

    @Slot(str, str, bool, result="QVariantMap")
    def login_with(self, username: str, password: str, remember: bool) -> dict:
        """Login de la ventana de inicio con la casilla «Recordar usuario y clave»."""
        payload = self.login(username, password)
        return self._finish_login(payload, bool(remember))

    @Slot(bool, result="QVariantMap")
    def login_remembered(self, remember: bool) -> dict:
        """«Entrar» con el usuario recordado (sin escribir la clave). Si se
        desmarcó «Recordar», entra igual y lo olvida para la próxima vez."""
        licensing = getattr(self.ctx, "licensing", None)
        if licensing is None:
            return _fail("Licencia no disponible")
        payload = licensing.login_remembered()
        self._logged = bool(payload.get("ok"))
        self.loggedChanged.emit()
        self.masterChanged.emit()
        payload = self._finish_login(payload, bool(remember))
        if self._logged:
            self.loginAccepted.emit()
        return payload

    @Slot(result="QVariantMap")
    def remembered(self) -> dict:
        """Usuario recordado en esta PC (vacío si no hay o ya no vale)."""
        licensing = getattr(self.ctx, "licensing", None)
        user = licensing.remembered_user() if licensing else ""
        return _ok(username=user, active=bool(user))

    @Slot()
    def forget_remembered(self) -> None:
        licensing = getattr(self.ctx, "licensing", None)
        if licensing is not None:
            licensing.forget_session()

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


# ======================================================================
# Administración y análisis: proveedores, gastos, inicio y reportes
# ======================================================================

_WEEKDAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
_MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_DAYS_LONG = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
              "domingo"]


def long_date_es(day: date) -> str:
    """«lunes, 30 de noviembre de 2026»."""
    return f"{_DAYS_LONG[day.weekday()]}, {day.day} de {_MONTHS[day.month - 1]} de {day.year}"


class BusinessController(_Base):
    """Proveedores, gastos y los resúmenes de Inicio y Reportes (QML «Business»).

    Inicio y Reportes NO modifican el periodo de Estadísticas: calculan sus
    propios resúmenes con `StatsService.summary` sobre rangos fijos.
    """

    suppliersChanged = Signal()
    expensesChanged = Signal()
    dashboardChanged = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self._suppliers = TableModel(
            ["id", "name", "contact", "phone", "email", "category", "notes",
             "active", "estado", "ingredients", "spent"], self)
        self._expenses = TableModel(
            ["id", "date", "concept", "category", "amount", "method",
             "methodLabel", "supplier", "supplier_id", "notes"], self)
        self._recent = TableModel(
            ["id", "folio", "time", "order_type", "typeLabel", "payment_method",
             "methodLabel", "total", "customer"], self)
        self._supplier_search = ""
        self._exp_filter = {"date_from": "", "date_to": "", "category": "",
                            "search": ""}
        self._exp_summary: dict = {"total": 0.0, "count": 0, "by_category": []}
        self._dash: dict = {}
        bus = getattr(ctx, "bus", None)
        for name, slot in (("suppliersChanged", self.refresh_suppliers),
                           ("ingredientsChanged", self.refresh_suppliers),
                           ("expensesChanged", self.refresh_expenses),
                           ("expensesChanged", self.refresh_dashboard),
                           ("salesChanged", self.refresh_dashboard),
                           ("comandasChanged", self.refresh_dashboard),
                           ("ingredientsChanged", self.refresh_dashboard),
                           ("movementsChanged", self.refresh_dashboard)):
            try:
                getattr(bus, name).connect(slot)
            except Exception:
                pass
        self.refresh_suppliers()
        self.refresh_expenses()
        self.refresh_dashboard()

    @property
    def _svc(self):
        service = getattr(self.ctx, "business", None)
        if service is None:
            from app.core.services.business_service import BusinessService

            service = BusinessService(self.ctx.db, getattr(self.ctx, "bus", None))
            self.ctx.business = service
        return service

    # ------------------------------------------------------------------
    # Proveedores
    # ------------------------------------------------------------------

    @Property(QObject, constant=True)
    def suppliers(self):
        return self._suppliers

    @Slot()
    def refresh_suppliers(self) -> None:
        try:
            rows = self._svc.list_suppliers(self._supplier_search)
        except Exception:
            rows = []
        out = []
        for r in rows:
            active = int(r.get("active") or 0)
            out.append({
                "id": int(r["id"]), "name": r["name"], "contact": r.get("contact") or "",
                "phone": r.get("phone") or "", "email": r.get("email") or "",
                "category": r.get("category") or "", "notes": r.get("notes") or "",
                "active": active, "estado": "Activo" if active else "Inactivo",
                "ingredients": int(r.get("ingredients") or 0),
                "spent": float(r.get("spent") or 0),
            })
        self._suppliers.set_rows(out)
        self.suppliersChanged.emit()

    @Slot(str)
    def set_supplier_search(self, text: str) -> None:
        self._supplier_search = str(text or "")
        self.refresh_suppliers()

    @Slot(int, result="QVariantMap")
    def get_supplier(self, supplier_id: int) -> dict:
        row = self._svc.get_supplier(supplier_id)
        return _ok(supplier=dict(row)) if row else _fail("El proveedor ya no existe.")

    @Slot("QVariantMap", result="QVariantMap")
    def save_supplier(self, data: dict) -> dict:
        data = dict(data or {})
        sid = int(data.get("id") or 0)
        fields = dict(name=data.get("name", ""), contact=data.get("contact", ""),
                      phone=data.get("phone", ""), email=data.get("email", ""),
                      category=data.get("category", ""), notes=data.get("notes", ""))
        try:
            if sid:
                row = self._svc.update_supplier(sid, active=bool(data.get("active", True)),
                                                **fields)
                message = f"Proveedor «{row.get('name', '')}» actualizado."
            else:
                row = self._svc.add_supplier(**fields)
                message = f"Proveedor «{row.get('name', '')}» registrado."
        except Exception as exc:
            return _fail(exc)
        self.refresh_suppliers()
        return _ok(supplier=row, message=message)

    @Slot(int, result="QVariantMap")
    def delete_supplier(self, supplier_id: int) -> dict:
        return self.guarded(lambda: self._svc.delete_supplier(supplier_id),
                            "Proveedor eliminado.")

    @Slot(result="QVariantList")
    def supplier_options(self) -> list:
        try:
            rows = self._svc.list_suppliers(include_inactive=False)
        except Exception:
            rows = []
        return [{"label": "Sin proveedor", "value": 0}] + [
            {"label": r["name"], "value": int(r["id"])} for r in rows]

    # ------------------------------------------------------------------
    # Gastos
    # ------------------------------------------------------------------

    @Property(QObject, constant=True)
    def expenses(self):
        return self._expenses

    @Property("QVariantList", constant=True)
    def expenseCategories(self):
        from app.core.services.business_service import EXPENSE_CATEGORIES

        return list(EXPENSE_CATEGORIES)

    @Property("QVariantList", constant=True)
    def expenseMethods(self):
        from app.core.services.business_service import EXPENSE_METHODS

        return [{"label": v, "value": k} for k, v in EXPENSE_METHODS.items()]

    def _get_exp_total(self) -> float:
        return float(self._exp_summary.get("total") or 0)

    def _get_exp_count(self) -> int:
        return int(self._exp_summary.get("count") or 0)

    def _get_exp_by_cat(self) -> list:
        return [{"label": r["category"], "value": r["total"], "count": r["count"]}
                for r in self._exp_summary.get("by_category") or []]

    def _get_exp_filter(self) -> dict:
        return dict(self._exp_filter)

    expenseTotal = Property(float, _get_exp_total, notify=expensesChanged)
    expenseCount = Property(int, _get_exp_count, notify=expensesChanged)
    expensesByCategory = Property("QVariantList", _get_exp_by_cat, notify=expensesChanged)
    expenseFilter = Property("QVariantMap", _get_exp_filter, notify=expensesChanged)

    @Slot()
    def refresh_expenses(self) -> None:
        from app.core.services.business_service import EXPENSE_METHODS

        f = self._exp_filter
        try:
            rows = self._svc.list_expenses(f["date_from"], f["date_to"],
                                           f["category"], f["search"])
            self._exp_summary = self._svc.expense_summary(f["date_from"], f["date_to"])
        except Exception:
            rows, self._exp_summary = [], {"total": 0.0, "count": 0, "by_category": []}
        self._expenses.set_rows([{
            "id": int(r["id"]), "date": r["date"], "concept": r["concept"],
            "category": r["category"], "amount": float(r["amount"]),
            "method": r["method"], "methodLabel": EXPENSE_METHODS.get(r["method"], r["method"]),
            "supplier": r.get("supplier") or "", "supplier_id": int(r.get("supplier_id") or 0),
            "notes": r.get("notes") or "",
        } for r in rows])
        self.expensesChanged.emit()

    @Slot(str, str, str, str)
    def filter_expenses(self, date_from: str, date_to: str, category: str,
                        search: str) -> None:
        self._exp_filter = {"date_from": str(date_from or ""), "date_to": str(date_to or ""),
                            "category": str(category or ""), "search": str(search or "")}
        self.refresh_expenses()

    @Slot(str)
    def expense_period(self, preset: str) -> None:
        """Atajos de periodo: hoy | semana | mes | anio | todo."""
        today = date.today()
        start = ""
        if preset == "hoy":
            start = today.isoformat()
        elif preset == "semana":
            start = (today - timedelta(days=today.weekday())).isoformat()
        elif preset == "mes":
            start = today.replace(day=1).isoformat()
        elif preset == "anio":
            start = today.replace(month=1, day=1).isoformat()
        end = today.isoformat() if start else ""
        self._exp_filter.update(date_from=start, date_to=end)
        self.refresh_expenses()

    @Slot(int, result="QVariantMap")
    def get_expense(self, expense_id: int) -> dict:
        row = self._svc.get_expense(expense_id)
        return _ok(expense=dict(row)) if row else _fail("El gasto ya no existe.")

    @Slot("QVariantMap", result="QVariantMap")
    def save_expense(self, data: dict) -> dict:
        data = dict(data or {})
        eid = int(data.get("id") or 0)
        fields = dict(concept=data.get("concept", ""), amount=data.get("amount", 0),
                      category=data.get("category", "Otros"),
                      method=data.get("method", "efectivo"), day=data.get("date", ""),
                      supplier_id=int(data.get("supplier_id") or 0),
                      notes=data.get("notes", ""))
        try:
            if eid:
                row = self._svc.update_expense(eid, **fields)
                message = "Gasto actualizado."
            else:
                row = self._svc.add_expense(**fields)
                message = "Gasto registrado."
        except Exception as exc:
            return _fail(exc)
        self.refresh_expenses()
        return _ok(expense=row, message=message)

    @Slot(int, result="QVariantMap")
    def delete_expense(self, expense_id: int) -> dict:
        return self.guarded(lambda: self._svc.delete_expense(expense_id),
                            "Gasto eliminado.")

    @Slot(str, result="QVariantMap")
    def export_expenses(self, path: str) -> dict:
        path = SettingsController._local_path(path)
        try:
            headers = ["fecha", "concepto", "categoria", "monto", "metodo",
                       "proveedor", "notas"]
            data = [[r["date"], r["concept"], r["category"], r["amount"],
                     r["methodLabel"], r["supplier"], r["notes"]]
                    for r in self._expenses.rows]
            self._write_table(path, "Gastos", headers, data)
            return _ok(saved=path, message="Archivo exportado")
        except Exception as exc:
            return _fail(exc)

    @staticmethod
    def _write_table(path: str, sheet: str, headers: list, data: list) -> None:
        path = str(path or "")
        if path.startswith("file:"):
            from PySide6.QtCore import QUrl

            path = QUrl(path).toLocalFile()
        if path.lower().endswith(".csv"):
            from app.core.export import rows_to_csv

            rows_to_csv(path, headers, data)
        else:
            from app.core.export import rows_to_excel

            rows_to_excel(path, sheet, headers, data)

    # ------------------------------------------------------------------
    # Inicio (dashboard)
    # ------------------------------------------------------------------

    @Property(QObject, constant=True)
    def recentSales(self):
        return self._recent

    def _get_dash(self) -> dict:
        return dict(self._dash)

    dashboard = Property("QVariantMap", _get_dash, notify=dashboardChanged)

    def _summary(self, start: date, end: date) -> dict:
        try:
            return self.ctx.stats.summary(start.isoformat(), end.isoformat())
        except Exception:
            return {}

    @Slot()
    def refresh_dashboard(self) -> None:
        today = date.today()
        yesterday = today - timedelta(days=1)
        week_start = today - timedelta(days=6)
        month_start = today.replace(day=1)
        s_today = self._summary(today, today)
        s_yday = self._summary(yesterday, yesterday)
        s_week = self._summary(week_start, today)
        s_month = self._summary(month_start, today)
        kpi = (s_today.get("kpi") or {})
        k_y = (s_yday.get("kpi") or {})
        totals = {r.get("bucket"): float(r.get("total") or 0)
                  for r in s_week.get("by_day") or []}
        week = []
        for i in range(7):
            d = week_start + timedelta(days=i)
            week.append({"label": _WEEKDAYS[d.weekday()], "value": totals.get(d.isoformat(), 0.0),
                         "date": d.isoformat()})
        t_today = float(kpi.get("total_sales") or 0)
        t_yday = float(k_y.get("total_sales") or 0)
        delta = ((t_today - t_yday) / t_yday * 100.0) if t_yday > 0 else (100.0 if t_today else 0.0)
        try:
            month_exp = self._svc.expense_summary(month_start.isoformat(), today.isoformat())
        except Exception:
            month_exp = {"total": 0.0}
        m_sales = float((s_month.get("kpi") or {}).get("total_sales") or 0)
        self._dash = {
            "dateLabel": long_date_es(today),
            "todaySales": t_today,
            "todayTickets": int(kpi.get("ticket_count") or 0),
            "todayAvg": float(kpi.get("avg_ticket") or 0),
            "todayItems": int(kpi.get("items_sold") or 0),
            "yesterdaySales": t_yday,
            "deltaPct": round(delta, 1),
            "week": week,
            "weekTotal": round(sum(w["value"] for w in week), 2),
            "byMethod": [{"label": PAYMENT_METHODS.get(r.get("bucket"), r.get("bucket") or ""),
                          "value": float(r.get("total") or 0)}
                         for r in s_today.get("by_method") or []],
            "topToday": [{"label": r.get("name") or "", "value": float(r.get("quantity") or 0),
                          "revenue": float(r.get("revenue") or 0)}
                         for r in (s_week.get("top_products") or [])[:5]],
            "monthSales": m_sales,
            "monthExpenses": float(month_exp.get("total") or 0),
            "monthNet": round(m_sales - float(month_exp.get("total") or 0), 2),
            "lowStock": self._low_stock(),
        }
        try:
            recent = self.ctx.sales.recent_sales(8)
        except Exception:
            recent = []
        self._recent.set_rows([{
            "id": int(r["id"]), "folio": int(r["folio"]),
            "time": str(r["datetime"])[11:16] if str(r["datetime"])[:10] == today.isoformat()
            else str(r["datetime"])[5:16].replace("-", "/"),
            "order_type": r["order_type"], "typeLabel": ORDER_TYPES.get(r["order_type"], r["order_type"]),
            "payment_method": r["payment_method"],
            "methodLabel": PAYMENT_METHODS.get(r["payment_method"], r["payment_method"]),
            "total": float(r["total"] or 0), "customer": r.get("customer") or "",
        } for r in recent])
        self.dashboardChanged.emit()

    def _low_stock(self) -> list:
        try:
            rows = self.ctx.inventory.low_stock_ingredients()
        except Exception:
            return []
        return [{"id": int(r["id"]), "name": r["name"], "unit": r.get("unit") or "",
                 "stock": float(r.get("stock") or 0), "min_stock": float(r.get("min_stock") or 0)}
                for r in rows]

    # ------------------------------------------------------------------
    # Reportes
    # ------------------------------------------------------------------

    @Slot(str, str, result="QVariantMap")
    def report(self, date_from: str, date_to: str) -> dict:
        """Estado de resultados simplificado del periodo (ventas − gastos)."""
        try:
            start = date.fromisoformat(str(date_from))
            end = date.fromisoformat(str(date_to))
        except ValueError:
            return _fail("Las fechas deben tener el formato AAAA-MM-DD.")
        if end < start:
            return _fail("La fecha final es anterior a la inicial.")
        summ = self._summary(start, end)
        kpi = summ.get("kpi") or {}
        try:
            exp = self._svc.expense_summary(start.isoformat(), end.isoformat())
        except Exception:
            exp = {"total": 0.0, "count": 0, "by_category": []}
        try:
            wh = self.ctx.stats.warehouse_summary(start.isoformat(), end.isoformat())
        except Exception:
            wh = {}
        sales_total = float(kpi.get("total_sales") or 0)
        merma = float(wh.get("merma_value") or 0)
        return _ok(
            date_from=start.isoformat(), date_to=end.isoformat(),
            sales=sales_total, tickets=int(kpi.get("ticket_count") or 0),
            avg=float(kpi.get("avg_ticket") or 0), items=int(kpi.get("items_sold") or 0),
            tips=float(kpi.get("tips") or 0), taxes=float(kpi.get("taxes") or 0),
            discounts=float(kpi.get("discounts") or 0),
            expenses=float(exp.get("total") or 0), expenseCount=int(exp.get("count") or 0),
            merma=merma, net=round(sales_total - float(exp.get("total") or 0) - merma, 2),
            byMethod=[{"label": PAYMENT_METHODS.get(r.get("bucket"), r.get("bucket") or ""),
                       "value": float(r.get("total") or 0), "count": int(r.get("count") or 0)}
                      for r in summ.get("by_method") or []],
            byOrderType=[{"label": ORDER_TYPES.get(r.get("bucket"), r.get("bucket") or ""),
                          "value": float(r.get("total") or 0), "count": int(r.get("count") or 0)}
                         for r in summ.get("by_order_type") or []],
            expensesByCategory=[{"label": r["category"], "value": r["total"], "count": r["count"]}
                                for r in exp.get("by_category") or []],
            topProducts=[{"label": r.get("name") or "", "value": float(r.get("quantity") or 0),
                          "revenue": float(r.get("revenue") or 0)}
                         for r in summ.get("top_products") or []],
        )

    @Slot(str, str, str, str, result="QVariantMap")
    def export_report(self, kind: str, path: str, date_from: str, date_to: str) -> dict:
        """kind: ventas | gastos | productos | resumen → CSV o Excel."""
        path = SettingsController._local_path(path)
        try:
            if kind == "gastos":
                rows = self._svc.list_expenses(date_from, date_to, limit=100000)
                headers = ["fecha", "concepto", "categoria", "monto", "metodo", "proveedor", "notas"]
                data = [[r["date"], r["concept"], r["category"], r["amount"], r["method"],
                         r.get("supplier") or "", r.get("notes") or ""] for r in rows]
                sheet = "Gastos"
            elif kind == "productos":
                rep = self.report(date_from, date_to)
                if not rep.get("ok"):
                    return rep
                headers = ["producto", "cantidad", "importe"]
                data = [[r["label"], r["value"], r["revenue"]] for r in rep["topProducts"]]
                sheet = "Productos"
            elif kind == "resumen":
                rep = self.report(date_from, date_to)
                if not rep.get("ok"):
                    return rep
                headers = ["concepto", "importe"]
                data = [["Ventas", rep["sales"]], ["Tickets", rep["tickets"]],
                        ["Ticket promedio", rep["avg"]], ["Descuentos", rep["discounts"]],
                        ["Impuestos", rep["taxes"]], ["Propinas", rep["tips"]],
                        ["Gastos", rep["expenses"]], ["Merma", rep["merma"]],
                        ["Resultado", rep["net"]]]
                sheet = "Resumen"
            else:
                rows = self.ctx.stats.sales_rows(date_from, date_to)
                headers = ["folio", "fecha", "tipo", "metodo", "mesero", "cliente", "subtotal",
                           "descuento", "impuesto", "propina", "total"]
                data = [[r["folio"], str(r["datetime"])[:19], r["order_type"], r["payment_method"],
                         r.get("waiter") or "", r.get("customer") or "", r["subtotal"],
                         r["discount"], r["tax"], r["tip"], r["total"]] for r in rows]
                sheet = "Ventas"
            self._write_table(path, sheet, headers, data)
            return _ok(saved=path, rows=len(data), message=f"Reporte exportado ({len(data)} filas)")
        except Exception as exc:
            return _fail(exc)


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
        self.business = BusinessController(ctx, self)
        self.modifiers = ModifiersController(ctx, self)
        # El branding (nombre/logo en la barra principal) se refresca con
        # cualquier cambio de ajustes hecho desde QML.
        self.settings.settingsChanged.connect(self.bridge._refresh_branding)
        self._all = [
            self.bridge, self.theme, self.pos, self.catalog, self.inventory,
            self.stats, self.settings, self.security, self.alerts,
            self.comandas, self.licensing, self.clients, self.waiters,
            self.business, self.modifiers,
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
        bus.salesChanged.connect(self.waiters.refresh)
        bus.cashSessionChanged.connect(self.pos.refresh_cash)
        bus.settingsChanged.connect(self.pos.refresh_cash)

    def _register(self, engine) -> None:
        # Miniaturas de productos (recorte cover + esquinas + caché)
        try:
            from app.bridge.thumbnails import ThumbnailProvider

            if engine.imageProvider("thumbs") is None:
                self._thumbs = ThumbnailProvider()
                engine.addImageProvider("thumbs", self._thumbs)
        except Exception:  # noqa: BLE001 — sin proveedor se usa file://
            pass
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
        context.setContextProperty("Business", self.business)
        context.setContextProperty("Modifiers", self.modifiers)


def install(ctx, engine) -> Bridge:
    """Crea el puente y lo registra en el motor QML dado."""
    return Bridge(ctx, engine)
