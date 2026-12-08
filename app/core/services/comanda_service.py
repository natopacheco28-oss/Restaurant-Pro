"""Comandas de los meseros (cocina).

Cada comanda la envía un equipo Android (APK de meseros) por la red al PC
principal; aquí se guardan, se muestran en la página Cocina y avanzan por
estados hasta entregarse. También puede crearse una comanda local desde el
PC para pruebas.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from app.signals import SignalBus

STATUSES = ("pendiente", "en_preparacion", "lista", "entregada", "cancelada")

STATUS_LABELS = {
    "pendiente": "Pendiente",
    "en_preparacion": "En preparación",
    "lista": "Lista para servir",
    "entregada": "Entregada",
    "cancelada": "Cancelada",
}


class ComandaError(ValueError):
    """Datos de comanda inválidos."""


class ComandaService:
    """CRUD de comandas con folio y transiciones de estado."""

    def __init__(self, db: Any, bus: SignalBus) -> None:
        self.db = db
        self.bus = bus

    # ------------------------------------------------------------------
    # Creación
    # ------------------------------------------------------------------

    def create_comanda(
        self,
        items: list[dict],
        waiter: str = "",
        table_name: str = "",
        note: str = "",
        device: str = "",
        customer_id: int = 0,
        waiter_id: int = 0,
        created_by_id: int = 0,
        created_by_role: str = "",
    ) -> dict:
        """Crea una comanda con folio incremental. `items`:
        [{"product_id": int, "name": str, "qty": num, "note": str,
           "modifiers": [str, …]}, …].

        `modifiers` es opcional: líneas «Grupo: Opción» (ej. «Salsa: Pesto»)
        que se muestran a cocina y viajan en el JSON de `items`.

        `created_by_id`/`created_by_role`: usuario AUTENTICADO de la APK que
        la crea (propietario). Las comandas de la PC lo dejan vacío: son
        datos compartidos y nunca se borran al restablecer a un usuario.
        """
        clean_items: list[dict] = []
        for raw in items or []:
            name = str(raw.get("name") or "").strip()
            if not name:
                raise ComandaError("Cada producto de la comanda necesita nombre.")
            try:
                qty = float(raw.get("qty") or 1)
            except (TypeError, ValueError):
                qty = 1.0
            if qty <= 0:
                qty = 1.0
            modifiers = [
                str(m).strip() for m in (raw.get("modifiers") or [])
                if str(m).strip()
            ]
            clean_items.append({
                "product_id": int(raw.get("product_id") or 0),
                "name": name,
                "qty": qty,
                "note": str(raw.get("note") or "").strip(),
                "modifiers": modifiers,
            })
        if not clean_items:
            raise ComandaError("La comanda no tiene productos.")

        customer_id = self._resolve_customer(customer_id)
        waiter_id = self._resolve_waiter(waiter_id)
        if waiter_id:
            waiter = self.db.one(
                "SELECT name FROM waiters WHERE id = ?", (waiter_id,))["name"]
        created_by_id = self._resolve_waiter(created_by_id)
        created_by_role = (str(created_by_role or "").strip().lower()
                           if created_by_id else "")
        if created_by_role not in ("", "mesero", "cocina"):
            created_by_role = ""
        with self.db.transaction() as conn:  # folio sin carreras
            row = conn.execute(
                "SELECT COALESCE(MAX(folio), 0) + 1 AS next_folio "
                "FROM comandas").fetchone()
            folio = int(row["next_folio"])
            conn.execute(
                """
                INSERT INTO comandas (folio, waiter, table_name, note, items,
                                      status, device, customer_id, waiter_id,
                                      created_by_id, created_by_role)
                VALUES (?, ?, ?, ?, ?, 'pendiente', ?, ?, ?, ?, ?)
                """,
                (folio, (waiter or "").strip(), (table_name or "").strip(),
                 (note or "").strip(), json.dumps(clean_items, ensure_ascii=False),
                 (device or "").strip(), int(customer_id) if customer_id else None,
                 int(waiter_id) if waiter_id else None,
                 int(created_by_id) if created_by_id else None,
                 created_by_role),
            )
        payload = self.get_comanda(self._last_id())
        self.bus.comandasChanged.emit()
        return payload

    def _resolve_waiter(self, waiter_id: int) -> int:
        """Valida el mesero de la comanda (0/inválido/inactivo → 0)."""
        try:
            waiter_id = int(waiter_id or 0)
        except (TypeError, ValueError):
            return 0
        if waiter_id <= 0:
            return 0
        row = self.db.one(
            "SELECT id FROM waiters WHERE id = ? AND active = 1", (waiter_id,))
        return int(row["id"]) if row else 0

    def _resolve_customer(self, customer_id: int) -> int:
        """Valida el cliente de la comanda (0/inválido → sin cliente)."""
        try:
            customer_id = int(customer_id or 0)
        except (TypeError, ValueError):
            return 0
        if customer_id <= 0:
            return 0
        row = self.db.one("SELECT id FROM customers WHERE id = ?",
                          (customer_id,))
        return int(row["id"]) if row else 0

    def _last_id(self) -> int:
        row = self.db.one("SELECT COALESCE(MAX(id), 0) AS last_id FROM comandas")
        return int(row["last_id"] or 0)

    # ------------------------------------------------------------------
    # Consulta
    # ------------------------------------------------------------------

    def list_comandas(self, status: Optional[str] = None,
                      limit: int = 100, since_id: int = 0,
                      exclude_delivered: bool = False) -> list[dict]:
        """Comandas ordenadas por folio.

        `since_id` (polling de la APK cocina): solo comandas con id mayor.
        `exclude_delivered`: oculta entregadas/canceladas (cocina activa).
        """
        sql = "SELECT * FROM comandas"
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            if status not in STATUSES:
                raise ComandaError(f"Estado inválido: {status}")
            clauses.append("status = ?")
            params.append(status)
        if since_id:
            clauses.append("id > ?")
            params.append(int(since_id))
        if exclude_delivered:
            clauses.append(
                "status IN ('pendiente', 'en_preparacion', 'lista')")
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id ASC LIMIT ?"
        params.append(int(limit))
        return [self._decorate(dict(r)) for r in self.db.query(sql, params)]

    def get_comanda(self, comanda_id: int) -> dict:
        row = self.db.one("SELECT * FROM comandas WHERE id = ?",
                          (int(comanda_id),))
        if row is None:
            raise ComandaError(f"No existe la comanda #{comanda_id}.")
        return self._decorate(dict(row))

    def counts_by_status(self) -> dict:
        rows = self.db.query(
            "SELECT status, COUNT(*) AS n FROM comandas GROUP BY status")
        counts = {s: 0 for s in STATUSES}
        for row in rows:
            counts[str(row["status"])] = int(row["n"])
        return counts

    def _decorate(self, row: dict) -> dict:
        # Cliente de fidelidad (si la comanda lo lleva)
        if row.get("customer_id"):
            cust = self.db.one(
                "SELECT id, name, phone, points FROM customers WHERE id = ?",
                (int(row["customer_id"]),))
            if cust:
                row["customer_name"] = str(cust["name"])
                row["customer_phone"] = str(cust["phone"] or "")
                row["customer_points"] = int(cust["points"] or 0)
        if row.get("waiter_id") is None:
            row["waiter_id"] = 0
        if row.get("kitchen_id") is None:
            row["kitchen_id"] = 0
        row.setdefault("kitchen_user", "")
        if row.get("created_by_id") is None:
            row["created_by_id"] = 0
        row.setdefault("created_by_role", "")
        if "customer_name" not in row:
            row["customer_name"] = ""
            row["customer_phone"] = ""
            row["customer_points"] = 0
        try:
            items = json.loads(row.get("items") or "[]")
        except json.JSONDecodeError:
            items = []
        row["items"] = items
        def _item_lines(it: dict) -> list[str]:
            lines = [f"{it.get('qty', 1)} × {it.get('name', '')}"]
            for mod in it.get("modifiers") or []:
                lines.append(f"   · {mod}")
            if it.get("note"):
                lines.append(f"   ({it['note']})")
            return lines

        row["items_text"] = "\n".join(
            line for it in items for line in _item_lines(it))
        row["status_label"] = STATUS_LABELS.get(row.get("status", ""),
                                                row.get("status"))
        return row

    # ------------------------------------------------------------------
    # Datos propios de un usuario (restablecer / eliminar usuario)
    # ------------------------------------------------------------------

    def owned_count(self, user_id: int) -> int:
        """Comandas CREADAS por el usuario (created_by_id)."""
        row = self.db.one(
            "SELECT COUNT(*) AS n FROM comandas WHERE created_by_id = ?",
            (int(user_id),))
        return int(row["n"]) if row else 0

    # ------------------------------------------------------------------
    # Mesas del restaurante (compartidas PC ⇄ APK Android)
    # La PC (esta app) administra; los roles MESERO y COCINA de la APK
    # las leen para asignar y mostrar comandas por mesa.
    # ------------------------------------------------------------------

    def list_tables(self, only_active: bool = True) -> list[dict]:
        sql = "SELECT * FROM dining_tables"
        if only_active:
            sql += " WHERE active = 1"
        sql += " ORDER BY name COLLATE NOCASE"
        return [dict(r) for r in self.db.query(sql)]

    def add_table(self, name: str, seats: int = 4) -> dict:
        name = str(name or "").strip()
        if not name:
            raise ComandaError("El nombre de la mesa no puede quedar vacío.")
        dup = self.db.one(
            "SELECT id FROM dining_tables WHERE name = ? COLLATE NOCASE", (name,))
        if dup:
            raise ComandaError(f"Ya existe una mesa llamada «{name}».")
        try:
            seats = max(1, int(seats or 1))
        except (TypeError, ValueError):
            seats = 4
        self.db.execute(
            "INSERT INTO dining_tables (name, seats) VALUES (?, ?)",
            (name, seats))
        row = self.db.one(
            "SELECT * FROM dining_tables WHERE name = ? COLLATE NOCASE", (name,))
        self.bus.comandasChanged.emit()
        return dict(row)

    def set_table(self, table_id: int, name: str = "",
                  seats: Optional[int] = None,
                  active: Optional[bool] = None) -> dict:
        current = self.db.one(
            "SELECT * FROM dining_tables WHERE id = ?", (int(table_id),))
        if current is None:
            raise ComandaError("La mesa no existe.")
        new_name = (name or current["name"]).strip() or current["name"]
        if seats is None:
            seats = int(current["seats"])
        if active is None:
            active = bool(current["active"])
        self.db.execute(
            "UPDATE dining_tables SET name = ?, seats = ?, active = ? "
            "WHERE id = ?",
            (new_name, max(1, int(seats)), 1 if active else 0, int(table_id)))
        self.bus.comandasChanged.emit()
        row = self.db.one("SELECT * FROM dining_tables WHERE id = ?",
                          (int(table_id),))
        return dict(row)

    def delete_table(self, table_id: int) -> None:
        self.db.execute("DELETE FROM dining_tables WHERE id = ?",
                        (int(table_id),))
        self.bus.comandasChanged.emit()

    def open_comandas_by_table(self) -> dict:
        """Comandas activas agrupadas por mesa (PC/Caja las ve por mesa)."""
        rows = self.db.query(
            """
            SELECT table_name, COUNT(*) AS n
              FROM comandas
             WHERE status IN ('pendiente', 'en_preparacion', 'lista')
             GROUP BY table_name COLLATE NOCASE
            """
        )
        return {str(r["table_name"] or "Sin mesa"): int(r["n"]) for r in rows}

    # ------------------------------------------------------------------
    # Transiciones de estado (flujo de cocina)
    # ------------------------------------------------------------------

    def set_status(self, comanda_id: int, status: str,
                   kitchen_id: int = 0, kitchen_user: str = "") -> dict:
        """Avanza el estado. Con `kitchen_id`/`kitchen_user` (APK cocina)
        queda registrado, solo como dato informativo, quién de cocina la
        atendió. Cambiar el estado NO hace a cocina propietaria de la
        comanda (no se borra al restablecer/eliminar a ese usuario)."""
        if status not in STATUSES:
            raise ComandaError(f"Estado inválido: {status}")
        kitchen_id = self._resolve_waiter(kitchen_id)
        kitchen_user = str(kitchen_user or "").strip()
        if kitchen_id:
            kitchen_user = str(self.db.one(
                "SELECT name FROM waiters WHERE id = ?",
                (kitchen_id,))["name"])
        if kitchen_id or kitchen_user:
            self.db.execute(
                "UPDATE comandas SET status = ?, kitchen_id = ?, "
                "kitchen_user = ?, "
                "updated_at = datetime('now', 'localtime') WHERE id = ?",
                (status, kitchen_id or None, kitchen_user, int(comanda_id)),
            )
        else:
            self.db.execute(
                "UPDATE comandas SET status = ?, "
                "updated_at = datetime('now', 'localtime') WHERE id = ?",
                (status, int(comanda_id)),
            )
        payload = self.get_comanda(comanda_id)
        self.bus.comandasChanged.emit()
        return payload
