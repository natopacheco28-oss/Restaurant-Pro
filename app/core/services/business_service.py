"""Administración: proveedores y gastos operativos.

- Proveedores: directorio con contacto, teléfono, correo y rubro. Se
  vincula por NOMBRE con `ingredients.supplier` (texto libre heredado), de
  modo que el almacén y las compras siguen funcionando igual.
- Gastos: egresos del negocio que NO son compras de insumos (renta, luz,
  gas, nómina, mantenimiento…). Alimentan el resumen de Reportes e Inicio.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Optional

EXPENSE_CATEGORIES = [
    "Renta", "Servicios (luz, agua, gas)", "Nómina", "Insumos",
    "Mantenimiento", "Publicidad", "Impuestos", "Otros",
]
EXPENSE_METHODS = {"efectivo": "Efectivo", "tarjeta": "Tarjeta",
                   "transferencia": "Transferencia"}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class BusinessError(ValueError):
    """Datos de proveedor o gasto inválidos."""


class BusinessService:
    """Proveedores y gastos (tablas `suppliers` y `expenses`, migración v10)."""

    def __init__(self, db: Any, bus: Any = None) -> None:
        self.db = db
        self.bus = bus

    def _emit(self, name: str) -> None:
        signal = getattr(self.bus, name, None) if self.bus is not None else None
        if signal is not None:
            signal.emit()

    # ------------------------------------------------------------------
    # Proveedores
    # ------------------------------------------------------------------

    def list_suppliers(self, search: str = "", include_inactive: bool = True) -> list[dict]:
        sql = """
            SELECT s.*,
                   (SELECT COUNT(*) FROM ingredients i
                     WHERE trim(i.supplier) = s.name COLLATE NOCASE) AS ingredients,
                   (SELECT COALESCE(SUM(e.amount), 0) FROM expenses e
                     WHERE e.supplier_id = s.id) AS spent
            FROM suppliers s WHERE 1 = 1
        """
        params: list = []
        text = str(search or "").strip()
        if text:
            like = f"%{text}%"
            sql += (" AND (s.name LIKE ? OR s.contact LIKE ? OR s.phone LIKE ?"
                    " OR s.category LIKE ? OR s.email LIKE ?)")
            params += [like] * 5
        if not include_inactive:
            sql += " AND s.active = 1"
        sql += " ORDER BY s.active DESC, s.name COLLATE NOCASE"
        return self.db.query(sql, tuple(params))

    def get_supplier(self, supplier_id: int) -> Optional[dict]:
        return self.db.one("SELECT * FROM suppliers WHERE id = ?", (int(supplier_id),))

    def _clean_supplier(self, name: str, email: str, phone: str) -> tuple[str, str, str]:
        name = str(name or "").strip()
        if len(name) < 2:
            raise BusinessError("El nombre del proveedor debe tener al menos 2 caracteres.")
        email = str(email or "").strip()
        if email and not _EMAIL_RE.match(email):
            raise BusinessError("El correo electrónico no es válido.")
        phone = str(phone or "").strip()
        return name, email, phone

    def add_supplier(self, name: str, contact: str = "", phone: str = "",
                     email: str = "", category: str = "", notes: str = "") -> dict:
        name, email, phone = self._clean_supplier(name, email, phone)
        if self.db.one("SELECT id FROM suppliers WHERE name = ? COLLATE NOCASE", (name,)):
            raise BusinessError(f"Ya existe un proveedor llamado «{name}».")
        new_id = self.db.execute(
            "INSERT INTO suppliers (name, contact, phone, email, category, notes)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (name, str(contact or "").strip(), phone, email,
             str(category or "").strip(), str(notes or "").strip()))
        self._emit("suppliersChanged")
        return self.get_supplier(new_id) or {}

    def update_supplier(self, supplier_id: int, name: str, contact: str = "",
                        phone: str = "", email: str = "", category: str = "",
                        notes: str = "", active: bool = True) -> dict:
        current = self.get_supplier(supplier_id)
        if not current:
            raise BusinessError("El proveedor ya no existe.")
        name, email, phone = self._clean_supplier(name, email, phone)
        dup = self.db.one("SELECT id FROM suppliers WHERE name = ? COLLATE NOCASE AND id <> ?",
                          (name, int(supplier_id)))
        if dup:
            raise BusinessError(f"Ya existe un proveedor llamado «{name}».")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE suppliers SET name = ?, contact = ?, phone = ?, email = ?,"
                " category = ?, notes = ?, active = ? WHERE id = ?",
                (name, str(contact or "").strip(), phone, email,
                 str(category or "").strip(), str(notes or "").strip(),
                 1 if active else 0, int(supplier_id)))
            # Renombrado: los insumos que apuntaban al nombre anterior siguen
            # vinculados (el almacén guarda el proveedor como texto).
            if current["name"] != name:
                conn.execute(
                    "UPDATE ingredients SET supplier = ? WHERE trim(supplier) = ? COLLATE NOCASE",
                    (name, current["name"]))
        self._emit("suppliersChanged")
        if current["name"] != name:
            self._emit("ingredientsChanged")
        return self.get_supplier(supplier_id) or {}

    def delete_supplier(self, supplier_id: int) -> None:
        """Elimina el proveedor. Los gastos quedan sin proveedor y los
        insumos conservan el nombre como texto (no se pierde información)."""
        if not self.get_supplier(supplier_id):
            raise BusinessError("El proveedor ya no existe.")
        with self.db.transaction() as conn:
            conn.execute("UPDATE expenses SET supplier_id = NULL WHERE supplier_id = ?",
                         (int(supplier_id),))
            conn.execute("DELETE FROM suppliers WHERE id = ?", (int(supplier_id),))
        self._emit("suppliersChanged")
        self._emit("expensesChanged")

    def supplier_names(self) -> list[str]:
        rows = self.db.query(
            "SELECT name FROM suppliers WHERE active = 1 ORDER BY name COLLATE NOCASE")
        return [r["name"] for r in rows]

    # ------------------------------------------------------------------
    # Gastos
    # ------------------------------------------------------------------

    @staticmethod
    def _clean_expense(concept: str, amount: Any, category: str, method: str,
                       day: str) -> tuple[str, float, str, str, str]:
        concept = str(concept or "").strip()
        if len(concept) < 2:
            raise BusinessError("Describe el concepto del gasto.")
        try:
            value = round(float(amount), 2)
        except (TypeError, ValueError) as exc:
            raise BusinessError("El monto debe ser un número.") from exc
        if value <= 0:
            raise BusinessError("El monto debe ser mayor a 0.")
        category = str(category or "").strip() or "Otros"
        method = str(method or "efectivo").strip().lower()
        if method not in EXPENSE_METHODS:
            raise BusinessError("Método de pago inválido.")
        day = str(day or "").strip() or date.today().isoformat()
        if not _DATE_RE.match(day):
            raise BusinessError("La fecha debe tener el formato AAAA-MM-DD.")
        try:
            date.fromisoformat(day)
        except ValueError as exc:
            raise BusinessError("La fecha no es válida.") from exc
        return concept, value, category, method, day

    def add_expense(self, concept: str, amount: float, category: str = "Otros",
                    method: str = "efectivo", day: str = "",
                    supplier_id: int = 0, notes: str = "") -> dict:
        concept, value, category, method, day = self._clean_expense(
            concept, amount, category, method, day)
        sid = int(supplier_id or 0) or None
        if sid and not self.get_supplier(sid):
            raise BusinessError("El proveedor seleccionado ya no existe.")
        new_id = self.db.execute(
            "INSERT INTO expenses (date, concept, category, amount, method, supplier_id, notes)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (day, concept, category, value, method, sid, str(notes or "").strip()))
        self._emit("expensesChanged")
        return self.get_expense(new_id) or {}

    def update_expense(self, expense_id: int, concept: str, amount: float,
                       category: str = "Otros", method: str = "efectivo",
                       day: str = "", supplier_id: int = 0, notes: str = "") -> dict:
        if not self.get_expense(expense_id):
            raise BusinessError("El gasto ya no existe.")
        concept, value, category, method, day = self._clean_expense(
            concept, amount, category, method, day)
        sid = int(supplier_id or 0) or None
        self.db.execute(
            "UPDATE expenses SET date = ?, concept = ?, category = ?, amount = ?,"
            " method = ?, supplier_id = ?, notes = ? WHERE id = ?",
            (day, concept, category, value, method, sid, str(notes or "").strip(),
             int(expense_id)))
        self._emit("expensesChanged")
        return self.get_expense(expense_id) or {}

    def delete_expense(self, expense_id: int) -> None:
        if not self.get_expense(expense_id):
            raise BusinessError("El gasto ya no existe.")
        self.db.execute("DELETE FROM expenses WHERE id = ?", (int(expense_id),))
        self._emit("expensesChanged")

    def get_expense(self, expense_id: int) -> Optional[dict]:
        return self.db.one(
            "SELECT e.*, COALESCE(s.name, '') AS supplier FROM expenses e"
            " LEFT JOIN suppliers s ON s.id = e.supplier_id WHERE e.id = ?",
            (int(expense_id),))

    def list_expenses(self, date_from: str = "", date_to: str = "",
                      category: str = "", search: str = "",
                      limit: int = 1000) -> list[dict]:
        sql = ("SELECT e.*, COALESCE(s.name, '') AS supplier FROM expenses e"
               " LEFT JOIN suppliers s ON s.id = e.supplier_id WHERE 1 = 1")
        params: list = []
        if date_from:
            sql += " AND e.date >= ?"
            params.append(date_from)
        if date_to:
            sql += " AND e.date <= ?"
            params.append(date_to)
        if category:
            sql += " AND e.category = ?"
            params.append(category)
        text = str(search or "").strip()
        if text:
            sql += " AND (e.concept LIKE ? OR e.notes LIKE ? OR s.name LIKE ?)"
            params += [f"%{text}%"] * 3
        sql += " ORDER BY e.date DESC, e.id DESC LIMIT ?"
        params.append(int(limit))
        return self.db.query(sql, tuple(params))

    def expense_summary(self, date_from: str = "", date_to: str = "") -> dict:
        where, params = " WHERE 1 = 1", []
        if date_from:
            where += " AND date >= ?"
            params.append(date_from)
        if date_to:
            where += " AND date <= ?"
            params.append(date_to)
        total = self.db.one(
            f"SELECT COALESCE(SUM(amount), 0) AS t, COUNT(*) AS n FROM expenses{where}",
            tuple(params)) or {"t": 0, "n": 0}
        by_cat = self.db.query(
            f"SELECT category, SUM(amount) AS total, COUNT(*) AS n FROM expenses{where}"
            " GROUP BY category ORDER BY total DESC", tuple(params))
        return {"total": round(float(total["t"] or 0), 2), "count": int(total["n"] or 0),
                "by_category": [{"category": r["category"],
                                 "total": round(float(r["total"] or 0), 2),
                                 "count": int(r["n"] or 0)} for r in by_cat]}
