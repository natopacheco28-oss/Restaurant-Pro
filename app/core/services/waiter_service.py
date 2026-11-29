"""Meseros del restaurante: identidad para comandas (APK) y ventas.

Cada mesero tiene nombre y PIN opcional (4-6 dígitos). La APK envía la
comanda con el nombre/PIN del mesero y el programa identifica QUIÉN la
envió; al cobrar también se puede escoger el mesero que atendió y el
ticket lo imprime.
"""
from __future__ import annotations

import hashlib
import secrets
from typing import Any, Optional

from app.signals import SignalBus


class WaiterError(ValueError):
    """Datos de mesero inválidos."""


def _pin_digest(salt: str, pin: str) -> str:
    return hashlib.sha256((str(salt) + str(pin)).encode("utf-8")).hexdigest()


class WaiterService:
    """CRUD de meseros + verificación de PIN (comandas/ventas)."""

    def __init__(self, db: Any, bus: SignalBus) -> None:
        self.db = db
        self.bus = bus

    # -- consultas -------------------------------------------------------

    def list_waiters(self, only_active: bool = False) -> list[dict]:
        sql = "SELECT * FROM waiters"
        if only_active:
            sql += " WHERE active = 1"
        sql += " ORDER BY name COLLATE NOCASE"
        rows = []
        for r in self.db.query(sql):
            row = dict(r)
            row["has_pin"] = bool(row.get("pin_hash"))
            row.pop("pin_hash", None)
            row.pop("pin_salt", None)
            rows.append(row)
        return rows

    def get_waiter(self, waiter_id: int) -> dict:
        row = self.db.one("SELECT * FROM waiters WHERE id = ?", (int(waiter_id),))
        if row is None:
            raise WaiterError(f"No existe el mesero #{waiter_id}.")
        row = dict(row)
        row["has_pin"] = bool(row.get("pin_hash"))
        row.pop("pin_hash", None)
        row.pop("pin_salt", None)
        return row

    def resolve_name(self, waiter_id: int) -> str:
        """Nombre del mesero activo (cadena vacía si no existe/inactivo)."""
        row = self.db.one(
            "SELECT name FROM waiters WHERE id = ? AND active = 1",
            (int(waiter_id),))
        return str(row["name"]) if row else ""

    # -- mutaciones ------------------------------------------------------

    def add_waiter(self, name: str, pin: str = "") -> dict:
        name = str(name or "").strip()
        if len(name) < 2:
            raise WaiterError("El nombre del mesero necesita al menos "
                              "2 caracteres.")
        dup = self.db.one(
            "SELECT id FROM waiters WHERE name = ? COLLATE NOCASE", (name,))
        if dup:
            raise WaiterError(f"Ya existe un mesero llamado «{name}».")
        pin = str(pin or "").strip()
        self._validate_pin(pin)
        salt = secrets.token_hex(8)
        pin_hash = _pin_digest(salt, pin) if pin else ""
        self.db.execute(
            "INSERT INTO waiters (name, pin_hash, pin_salt) VALUES (?, ?, ?)",
            (name, pin_hash, salt))
        self.bus.waitersChanged.emit()
        row = self.db.one(
            "SELECT * FROM waiters WHERE name = ? COLLATE NOCASE", (name,))
        return self._clean(dict(row) if row else {})

    def set_waiter(self, waiter_id: int, name: Optional[str] = None,
                   active: Optional[bool] = None) -> dict:
        row = self.db.one("SELECT * FROM waiters WHERE id = ?",
                          (int(waiter_id),))
        if row is None:
            raise WaiterError(f"No existe el mesero #{waiter_id}.")
        new_name = str(row["name"] if name is None else name).strip()
        if len(new_name) < 2:
            raise WaiterError("El nombre del mesero necesita al menos "
                              "2 caracteres.")
        dup = self.db.one(
            "SELECT id FROM waiters WHERE name = ? COLLATE NOCASE AND id != ?",
            (new_name, int(waiter_id)))
        if dup:
            raise WaiterError(f"Ya existe un mesero llamado «{new_name}».")
        new_active = int(row["active"]) if active is None else (1 if active else 0)
        self.db.execute(
            "UPDATE waiters SET name = ?, active = ? WHERE id = ?",
            (new_name, new_active, int(waiter_id)))
        self.bus.waitersChanged.emit()
        return self.get_waiter(waiter_id)

    def set_pin(self, waiter_id: int, pin: str = "") -> dict:
        pin = str(pin or "").strip()
        self._validate_pin(pin)
        salt = secrets.token_hex(8)
        self.db.execute(
            "UPDATE waiters SET pin_hash = ?, pin_salt = ? WHERE id = ?",
            (_pin_digest(salt, pin) if pin else "", salt if pin else "",
             int(waiter_id)))
        self.bus.waitersChanged.emit()
        return self.get_waiter(waiter_id)

    # -- verificación (APK) ----------------------------------------------

    def verify(self, name: str, pin: str = "") -> Optional[dict]:
        """Mesero ACTIVO cuyo nombre coincide y cuyo PIN (si tiene) es válido."""
        name = str(name or "").strip()
        if not name:
            return None
        row = self.db.one(
            "SELECT * FROM waiters WHERE name = ? COLLATE NOCASE AND active = 1",
            (name,))
        if row is None:
            return None
        if row["pin_hash"]:
            digest = _pin_digest(row["pin_salt"], str(pin or ""))
            if not secrets.compare_digest(digest, str(row["pin_hash"])):
                return None
        result = dict(row)
        result.pop("pin_hash", None)
        result.pop("pin_salt", None)
        return result

    def name_exists(self, name: str) -> bool:
        row = self.db.one(
            "SELECT id FROM waiters WHERE name = ? COLLATE NOCASE AND active = 1",
            (str(name or "").strip(),))
        return row is not None

    # -- helpers ---------------------------------------------------------

    @staticmethod
    def _validate_pin(pin: str) -> None:
        if pin and (not pin.isdigit() or not 4 <= len(pin) <= 6):
            raise WaiterError("El PIN debe tener de 4 a 6 dígitos "
                              "(solo números).")

    @staticmethod
    def _clean(row: dict) -> dict:
        row["has_pin"] = bool(row.get("pin_hash"))
        row.pop("pin_hash", None)
        row.pop("pin_salt", None)
        return row
