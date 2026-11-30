"""Meseros del restaurante: identidad para comandas (APK) y ventas.

Cada mesero tiene nombre y PIN opcional (4-6 dígitos). La APK envía la
comanda con el nombre/PIN del mesero y el programa identifica QUIÉN la
envió; al cobrar también se puede escoger el mesero que atendió y el
ticket lo imprime.
"""
from __future__ import annotations

import hashlib
import secrets
import unicodedata
from typing import Any, Optional

from app.signals import SignalBus


class WaiterError(ValueError):
    """Datos de mesero inválidos."""


ROLES = ("mesero", "cocina")
ROLE_LABELS = {"mesero": "Mesero", "cocina": "Cocina"}


def _pin_digest(salt: str, pin: str) -> str:
    return hashlib.sha256((str(salt) + str(pin)).encode("utf-8")).hexdigest()


def norm_name(name: str) -> str:
    """Nombre comparable: sin acentos, minúsculas, espacios colapsados.

    Así la APK coincide aunque escriban «JOSE» por «José» o «ana lopez»
    por «Ana López».
    """
    text = unicodedata.normalize("NFD", str(name or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.casefold().split())


class WaiterService:
    """CRUD de meseros + verificación de PIN (comandas/ventas)."""

    def __init__(self, db: Any, bus: SignalBus) -> None:
        self.db = db
        self.bus = bus

    # -- consultas -------------------------------------------------------

    def list_waiters(self, only_active: bool = False,
                     role: Optional[str] = None) -> list[dict]:
        sql = "SELECT * FROM waiters"
        cond = []
        if only_active:
            cond.append("active = 1")
        if role is not None:
            cond.append("role = ?")
        if cond:
            sql += " WHERE " + " AND ".join(cond)
        sql += " ORDER BY name COLLATE NOCASE"
        params = tuple([role] if role is not None else [])
        rows = []
        for r in self.db.query(sql, params):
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

    def add_waiter(self, name: str, pin: str = "",
                   role: str = "mesero") -> dict:
        name = str(name or "").strip()
        if len(name) < 2:
            raise WaiterError("El nombre del personal necesita al menos "
                              "2 caracteres.")
        role = str(role or "mesero").strip().lower()
        if role not in ROLES:
            raise WaiterError("El rol debe ser «mesero» o «cocina».")
        if self._norm_dup(name):
            raise WaiterError(f"Ya existe un personal llamado «{name}».")
        pin = str(pin or "").strip()
        self._validate_pin(pin)
        salt = secrets.token_hex(8)
        pin_hash = _pin_digest(salt, pin) if pin else ""
        self.db.execute(
            "INSERT INTO waiters (name, pin_hash, pin_salt, role) "
            "VALUES (?, ?, ?, ?)", (name, pin_hash, salt, role))
        self.bus.waitersChanged.emit()
        row = self.db.one(
            "SELECT * FROM waiters WHERE name = ? COLLATE NOCASE", (name,))
        return self._clean(dict(row) if row else {})

    def set_waiter(self, waiter_id: int, name: Optional[str] = None,
                   active: Optional[bool] = None,
                   role: Optional[str] = None) -> dict:
        row = self.db.one("SELECT * FROM waiters WHERE id = ?",
                          (int(waiter_id),))
        if row is None:
            raise WaiterError(f"No existe el personal #{waiter_id}.")
        new_name = str(row["name"] if name is None else name).strip()
        if len(new_name) < 2:
            raise WaiterError("El nombre del personal necesita al menos "
                              "2 caracteres.")
        new_role = str(row["role"] if role is None else role).strip().lower()
        if new_role not in ROLES:
            raise WaiterError("El rol debe ser «mesero» o «cocina».")
        if self._norm_dup(new_name, exclude_id=int(waiter_id)):
            raise WaiterError(f"Ya existe un personal llamado «{new_name}».")
        new_active = int(row["active"]) if active is None else (1 if active else 0)
        self.db.execute(
            "UPDATE waiters SET name = ?, active = ?, role = ? WHERE id = ?",
            (new_name, new_active, new_role, int(waiter_id)))
        self.bus.waitersChanged.emit()
        return self.get_waiter(waiter_id)

    def delete_waiter(self, waiter_id: int) -> dict:
        """Elimina al personal PERMANENTEMENTE (deja de existir en la APK).

        Las comandas que envió conservan su nombre en el texto histórico;
        solo se limpia la referencia waiter_id para no romper la FK.
        """
        row = self.db.one("SELECT * FROM waiters WHERE id = ?",
                          (int(waiter_id),))
        if row is None:
            raise WaiterError(f"No existe el personal #{waiter_id}.")
        self.db.execute(
            "UPDATE comandas SET waiter_id = NULL WHERE waiter_id = ?",
            (int(waiter_id),))
        self.db.execute("DELETE FROM waiters WHERE id = ?",
                        (int(waiter_id),))
        self.bus.waitersChanged.emit()
        result = self._clean(dict(row))
        return result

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

    def verify(self, name: str, pin: str = "",
               role: Optional[str] = None) -> Optional[dict]:
        """Personal ACTIVO cuyo nombre coincide y cuyo PIN (si tiene) vale.

        Con `role`, además exige que su rol coincida (login de la APK).
        """
        name = str(name or "").strip()
        if not name:
            return None
        row = None
        for candidate in self.db.query("SELECT * FROM waiters WHERE active = 1"):
            if norm_name(candidate["name"]) == norm_name(name):
                row = candidate
                break
        if row is None:
            return None
        if row["pin_hash"]:
            digest = _pin_digest(row["pin_salt"], str(pin or ""))
            if not secrets.compare_digest(digest, str(row["pin_hash"])):
                return None
        if role is not None and str(row["role"] or "mesero") != role:
            return None
        result = dict(row)
        result.pop("pin_hash", None)
        result.pop("pin_salt", None)
        return result

    def name_exists(self, name: str) -> bool:
        """¿Hay personal ACTIVO cuyo nombre coincida (sin acentos/caso)?"""
        wanted = norm_name(name)
        if not wanted:
            return False
        for row in self.db.query("SELECT name FROM waiters WHERE active = 1"):
            if norm_name(row["name"]) == wanted:
                return True
        return False

    def _norm_dup(self, name: str, exclude_id: int = 0) -> bool:
        """Nombre ya usado por OTRO personal (activo o no)."""
        wanted = norm_name(name)
        for row in self.db.query("SELECT id, name FROM waiters"):
            if int(row["id"]) == int(exclude_id):
                continue
            if norm_name(row["name"]) == wanted:
                return True
        return False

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
