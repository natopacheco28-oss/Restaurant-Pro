"""Clientes y puntos de fidelidad (opción activable en Ajustes → Seguridad).

Regla del negocio (configurable en Ajustes → Seguridad): por cada
`loyalty.pesos_per_point` pesos de compra el cliente gana 1 punto, y cada
punto vale `loyalty.point_value` pesos. Los clientes se registran en automático al crear
una comanda (PC o APK) y también al cobrar; el ticket muestra cuántos
puntos ganó y su balance.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from app.signals import SignalBus

_PHONE_CLEAN = re.compile(r"[^0-9]")


class CustomerError(ValueError):
    """Datos de cliente inválidos."""


# Límites de los ajustes del programa de puntos
MAX_PESOS_PER_POINT = 1_000_000.0
MAX_POINT_VALUE = 100_000.0


def loyalty_point_value(settings: Any) -> float:
    """Valor de 1 punto en pesos; 1.0 si el ajuste falta o no es válido."""
    try:
        value = float(settings.get("loyalty.point_value", 1))
    except (TypeError, ValueError, AttributeError):
        return 1.0
    if value != value or value <= 0 or value > MAX_POINT_VALUE:   # NaN / fuera de rango
        return 1.0
    return value


def validate_loyalty_rules(pesos_per_point: Any, point_value: Any) -> tuple[float, float]:
    """Valida los dos ajustes del programa de puntos (lanza ValueError)."""
    try:
        rate = float(str(pesos_per_point).replace(",", ".").replace("$", "").strip())
    except ValueError:
        raise ValueError("Escribe cuántos pesos de compra dan 1 punto (por ejemplo 100).")
    try:
        value = float(str(point_value).replace(",", ".").replace("$", "").strip())
    except ValueError:
        raise ValueError("Escribe cuánto vale 1 punto en pesos (por ejemplo 1 o 0.50).")
    if rate != rate or rate <= 0 or rate > MAX_PESOS_PER_POINT:
        raise ValueError("Los pesos de compra por punto deben ser mayores a 0.")
    if value != value or value <= 0 or value > MAX_POINT_VALUE:
        raise ValueError("El valor de 1 punto debe ser mayor a $0.")
    return round(rate, 2), round(value, 2)


class CustomerService:
    """Registro de clientes y balance de puntos (kardex en customer_points)."""

    def __init__(self, db: Any, bus: SignalBus, settings: Any) -> None:
        self.db = db
        self.bus = bus
        self.settings = settings

    # ------------------------------------------------------------------
    # Configuración del programa de puntos
    # ------------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        try:
            return bool(self.settings.get("loyalty.enabled", False))
        except Exception:
            return False

    @property
    def pesos_per_point(self) -> float:
        try:
            rate = float(self.settings.get("loyalty.pesos_per_point", 100) or 100)
        except (TypeError, ValueError):
            rate = 100.0
        return rate if rate > 0 else 100.0

    @property
    def point_value(self) -> float:
        """Cuánto vale 1 punto en pesos (Ajustes → Seguridad)."""
        return loyalty_point_value(self.settings)

    def points_money(self, points: int) -> float:
        """Valor en pesos de un saldo de puntos."""
        return round(int(points or 0) * self.point_value, 2)

    def points_for_total(self, total: float) -> int:
        """Puntos que gana una compra según el total (1 por cada
        `pesos_per_point` pesos)."""
        if not self.enabled or total <= 0:
            return 0
        return int(float(total) // self.pesos_per_point)

    # ------------------------------------------------------------------
    # Registro (idempotente: misma phone/name → mismo cliente)
    # ------------------------------------------------------------------

    def register(self, name: str, phone: str = "",
                 notes: str = "") -> dict:
        """Registra (o reutiliza) un cliente. Auto-registro de comandas."""
        name = str(name or "").strip()
        if len(name) < 2:
            raise CustomerError(
                "El nombre del cliente necesita al menos 2 caracteres.")
        phone = _PHONE_CLEAN.sub("", str(phone or ""))
        if phone and len(phone) < 7:
            raise CustomerError("El teléfono no es válido (mínimo 7 dígitos).")

        existing: Optional[dict] = None
        if phone:
            existing = self.db.one(
                "SELECT * FROM customers WHERE phone = ?", (phone,))
        if existing is None:
            existing = self.db.one(
                "SELECT * FROM customers WHERE name = ? COLLATE NOCASE",
                (name,))
        if existing is not None:
            # Reactiva si estaba inactivo y completa datos faltantes
            if not int(existing["active"] or 0):
                self.db.execute(
                    "UPDATE customers SET active = 1 WHERE id = ?",
                    (int(existing["id"]),))
            if phone and not str(existing["phone"] or ""):
                self.db.execute(
                    "UPDATE customers SET phone = ? WHERE id = ?",
                    (phone, int(existing["id"])))
            self.bus.customersChanged.emit()
            return self.get_customer(int(existing["id"]))

        self.db.execute(
            """
            INSERT INTO customers (name, phone, notes)
            VALUES (?, ?, ?)
            """,
            (name, phone, (notes or "").strip()),
        )
        row = self.db.one(
            "SELECT * FROM customers WHERE id = last_insert_rowid()")
        self.bus.customersChanged.emit()
        return dict(row) if row else {}

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def list_customers(self, search: str = "", only_active: bool = True,
                       limit: int = 300) -> list[dict]:
        sql = """SELECT c.*,
                   (SELECT COUNT(*) FROM customer_points h
                     WHERE h.customer_id = c.id AND h.delta > 0) AS visits
                 FROM customers c"""
        clauses: list[str] = []
        params: list[Any] = []
        if only_active:
            clauses.append("c.active = 1")
        term = str(search or "").strip()
        if term:
            clauses.append("(c.name LIKE ? OR c.phone LIKE ?)")
            like = f"%{term}%"
            params.extend([like, like])
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY c.name COLLATE NOCASE LIMIT ?"
        params.append(int(limit))
        return [dict(r) for r in self.db.query(sql, params)]

    def get_customer(self, customer_id: int) -> dict:
        row = self.db.one("SELECT * FROM customers WHERE id = ?",
                          (int(customer_id),))
        if row is None:
            raise CustomerError(f"No existe el cliente #{customer_id}.")
        return dict(row)

    def points_history(self, customer_id: int, limit: int = 50) -> list[dict]:
        return [dict(r) for r in self.db.query(
            """
            SELECT h.*, s.folio AS sale_folio
              FROM customer_points h
              LEFT JOIN sales s ON s.id = h.sale_id
             WHERE h.customer_id = ?
             ORDER BY h.id DESC LIMIT ?
            """,
            (int(customer_id), int(limit)))]

    def set_active(self, customer_id: int, active: bool = True) -> dict:
        self.get_customer(customer_id)  # valida existencia
        self.db.execute(
            "UPDATE customers SET active = ? WHERE id = ?",
            (1 if active else 0, int(customer_id)))
        self.bus.customersChanged.emit()
        return self.get_customer(customer_id)

    # ------------------------------------------------------------------
    # Edición y baja (admin del negocio)
    # ------------------------------------------------------------------

    def update_customer(self, customer_id: int, name: str = "",
                        phone: str = "", notes: str = "") -> dict:
        """Actualiza nombre, teléfono y notas de un cliente existente."""
        existing = self.get_customer(customer_id)
        if name is None:
            name = ""
        name = str(name).strip() or str(existing["name"] or "").strip()
        if len(name) < 2:
            raise CustomerError(
                "El nombre del cliente necesita al menos 2 caracteres.")
        phone = _PHONE_CLEAN.sub("", str(phone or ""))
        if phone and len(phone) < 7:
            raise CustomerError("El teléfono no es válido (mínimo 7 dígitos).")
        notes = (notes or "").strip()
        self.db.execute(
            "UPDATE customers SET name = ?, phone = ?, notes = ? WHERE id = ?",
            (name, phone, notes, int(customer_id)))
        self.bus.customersChanged.emit()
        return self.get_customer(int(customer_id))

    def delete_customer(self, customer_id: int) -> dict:
        """Elimina un cliente y su kardex de puntos (CONFIRMAR en la UI).

        Las ventas y comandas que lo referencian NO se borran (son registro
        contable/operativo): solo se desliga el cliente (customer_id = NULL)
        en la misma transacción. Antes, la referencia sin ON DELETE hacía
        fallar el borrado con «FOREIGN KEY constraint failed».
        """
        customer = self.get_customer(customer_id)  # valida existencia
        cid = int(customer_id)
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE sales SET customer_id = NULL WHERE customer_id = ?",
                (cid,))
            conn.execute(
                "UPDATE comandas SET customer_id = NULL WHERE customer_id = ?",
                (cid,))
            conn.execute(
                "DELETE FROM customer_points WHERE customer_id = ?", (cid,))
            conn.execute("DELETE FROM customers WHERE id = ?", (cid,))
        try:
            self.bus.comandasChanged.emit()
        except AttributeError:
            pass
        self.bus.customersChanged.emit()
        return dict(customer)

    def adjust_points(self, customer_id: int, delta: int,
                     concept: str = "Ajuste manual") -> dict:
        """Suma/resta puntos manualmente (admin) y registra el movimiento."""
        customer = self.get_customer(customer_id)
        delta = int(round(float(delta)))
        balance = int(customer["points"] or 0) + delta
        if balance < 0:
            balance = 0
            delta = -int(customer["points"] or 0)
        self.db.execute(
            "UPDATE customers SET points = ?, "
            "earned_total = earned_total + ? WHERE id = ?",
            (balance, max(delta, 0), int(customer_id)))
        self.db.execute(
            "INSERT INTO customer_points "
            "(customer_id, sale_id, delta, balance, concept) "
            "VALUES (?, NULL, ?, ?, ?)",
            (int(customer_id), delta, balance,
             str(concept or "Ajuste manual").strip() or "Ajuste manual"))
        self.bus.customersChanged.emit()
        return self.get_customer(int(customer_id))

    # ------------------------------------------------------------------
    # Acumulación de puntos (misma transacción que el cobro de la venta)
    # ------------------------------------------------------------------

    def award_for_sale(self, db: Any, sale_id: int, customer_id: int,
                       total: float) -> dict:
        """Suma los puntos de la venta DENTRO de la transacción del cobro.

        NO abre transacción propia: `SalesService.checkout` la invoca con la
        misma conexión para que venta y puntos queden atómicos. Devuelve
        {"earned", "balance", "name", "registered"} para el ticket.
        """
        customer = db.one("SELECT id, name, points FROM customers WHERE id = ?",
                          (int(customer_id),))
        if customer is None:
            return {"earned": 0, "balance": 0, "name": "", "registered": False}

        earned = self.points_for_total(total)
        balance = int(customer["points"] or 0) + earned
        if earned > 0:
            db.execute(
                "UPDATE customers SET points = ?, earned_total = earned_total + ? "
                "WHERE id = ?",
                (balance, earned, int(customer_id)))
            db.execute(
                """
                INSERT INTO customer_points
                    (customer_id, sale_id, delta, balance, concept)
                VALUES (?, ?, ?, ?, 'Compra')
                """,
                (int(customer_id), int(sale_id) if sale_id else None,
                 earned, balance))
        return {"earned": earned, "balance": balance,
                "name": str(customer["name"] or ""), "registered": True}
