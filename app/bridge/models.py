"""Modelos de listas/tablas para QML (QAbstractListModel).

`TableModel` es genérico: se construye con la lista de roles y se alimenta
con `set_rows(list[dict])`. Cada rol corresponde a una clave del diccionario.
Los modelos concretos del sistema solo fijan sus roles.
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import (
    QByteArray,
    Property,
    QAbstractListModel,
    QModelIndex,
    Qt,
    Signal,
)


class TableModel(QAbstractListModel):
    """Modelo genérico diccionario→roles para ListView/TableView en QML."""

    rowsChanged = Signal()

    def __init__(self, roles: list[str], parent=None):
        super().__init__(parent)
        self._names = list(roles)
        self._roles = {
            Qt.ItemDataRole.UserRole + 1 + i: name
            for i, name in enumerate(self._names)
        }
        self._rows: list[dict] = []

    # --- API Qt ---------------------------------------------------------

    def roleNames(self):  # noqa: N802 (API de Qt)
        return {int(role): QByteArray(name.encode())
                for role, name in self._roles.items()}

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def _get_count(self) -> int:
        return len(self._rows)

    count = Property(int, _get_count, notify=rowsChanged)

    def _get_rows(self) -> list:
        return self._rows

    rows = Property(list, _get_rows, notify=rowsChanged)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        name = self._roles.get(role)
        if name is None:
            return None
        row = self._rows[index.row()]
        value = row.get(name, "")
        if value is None:
            return ""
        return value

    # --- API Python -----------------------------------------------------

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()
        self.rowsChanged.emit()

    def update_value(self, row_index: int, role: str, value: Any) -> None:
        """Actualiza una celda y notifica (sin resetear el modelo)."""
        if not (0 <= row_index < len(self._rows)):
            return
        self._rows[row_index][role] = value
        role_id = next((r for r, n in self._roles.items() if n == role), None)
        if role_id is not None:
            idx = self.index(row_index)
            self.dataChanged.emit(idx, idx, [int(role_id)])


# ----------------------------------------------------------------------
# Modelos concretos del sistema
# ----------------------------------------------------------------------

class CategoriesModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(["id", "name", "sort", "product_count"], parent)


class ProductsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "name", "price", "category_id", "category_name",
             "image", "available", "recipe_count"], parent)


class CartModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["product_id", "name", "unit_price", "quantity", "note",
             "line_total", "image", "modifiers_text"], parent)


class SalesModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "folio", "datetime", "order_type", "payment_method",
             "total", "customer", "waiter"], parent)


class SaleItemsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["product_name", "unit_price", "quantity", "note", "line_total",
             "modifiers_text"], parent)


class IngredientsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "name", "unit", "itype", "stock", "min_stock",
             "ideal_stock", "cost", "supplier", "warning_days", "estado",
             "is_low"], parent)


class MovementsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "datetime", "ingredient_name", "type", "quantity",
             "unit", "unit_cost", "stock_after", "lot_number", "reason",
             "user", "note"], parent)


class LotsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "ingredient_id", "ingredient_name", "lot_number",
             "expiration_date", "quantity", "days_left", "estado", "unit",
             "unit_cost", "value"], parent)


class StaleModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "name", "unit", "stock", "days_stale", "value", "last_out"],
            parent)


class ShoppingListsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(["id", "note", "status", "created_at"], parent)


class ShoppingItemsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["item_id", "name", "quantity", "unit", "estimated_cost",
             "supplier", "checked", "ingredient_id"], parent)


class AlertsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["key", "kind", "title", "content", "ingredient_id", "severity"],
            parent)


class ComandasModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["id", "folio", "waiter", "table_name", "note", "items",
             "items_text", "status", "status_label", "device",
             "customer_id", "customer_name", "customer_phone",
             "customer_points", "created_at", "updated_at"],
            parent)


class WaitersModel(TableModel):
    """Personal (meseros y cocina) para tablas/selectores."""
    def __init__(self, parent=None):
        super().__init__(["id", "name", "role", "roleLabel", "active",
                          "has_pin", "label", "estado", "pinLabel",
                          "sales_month", "tickets_month", "comandas_month"],
                         parent)


class CustomersModel(TableModel):
    """Clientes con puntos de fidelidad (combo de comanda/cobro)."""
    def __init__(self, parent=None):
        super().__init__(["id", "name", "phone", "points", "active",
                          "visits", "notes", "label"], parent)


class TablesModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(["id", "name", "seats", "active"], parent)


class DevicesModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(["ip", "role", "name", "last_seen"], parent)


class BackupsModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(["path", "name", "size_kb", "modified", "date", "kind"],
                         parent)


class SimplePairsModel(TableModel):
    """Pares label/value para combos (tipos, motivos, impresoras…)."""
    def __init__(self, parent=None):
        super().__init__(["label", "value"], parent)


class RecipeModel(TableModel):
    def __init__(self, parent=None):
        super().__init__(
            ["ingredient_id", "ingredient_name", "unit", "quantity"], parent)
