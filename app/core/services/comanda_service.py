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
    ) -> dict:
        """Crea una comanda con folio incremental. `items`:
        [{"product_id": int, "name": str, "qty": num, "note": str}, …]."""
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
            clean_items.append({
                "product_id": int(raw.get("product_id") or 0),
                "name": name,
                "qty": qty,
                "note": str(raw.get("note") or "").strip(),
            })
        if not clean_items:
            raise ComandaError("La comanda no tiene productos.")

        with self.db.transaction() as conn:  # folio sin carreras
            row = conn.execute(
                "SELECT COALESCE(MAX(folio), 0) + 1 AS next_folio "
                "FROM comandas").fetchone()
            folio = int(row["next_folio"])
            conn.execute(
                """
                INSERT INTO comandas (folio, waiter, table_name, note, items,
                                      status, device)
                VALUES (?, ?, ?, ?, ?, 'pendiente', ?)
                """,
                (folio, (waiter or "").strip(), (table_name or "").strip(),
                 (note or "").strip(), json.dumps(clean_items, ensure_ascii=False),
                 (device or "").strip()),
            )
        payload = self.get_comanda(self._last_id())
        self.bus.comandasChanged.emit()
        return payload

    def _last_id(self) -> int:
        row = self.db.one("SELECT COALESCE(MAX(id), 0) AS last_id FROM comandas")
        return int(row["last_id"] or 0)

    # ------------------------------------------------------------------
    # Consulta
    # ------------------------------------------------------------------

    def list_comandas(self, status: Optional[str] = None,
                      limit: int = 100) -> list[dict]:
        sql = "SELECT * FROM comandas"
        params: list[Any] = []
        if status:
            if status not in STATUSES:
                raise ComandaError(f"Estado inválido: {status}")
            sql += " WHERE status = ?"
            params.append(status)
        sql += " ORDER BY id DESC LIMIT ?"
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
        try:
            items = json.loads(row.get("items") or "[]")
        except json.JSONDecodeError:
            items = []
        row["items"] = items
        row["items_text"] = "\n".join(
            f"{it.get('qty', 1)} × {it.get('name', '')}"
            + (f"  ({it['note']})" if it.get("note") else "")
            for it in items)
        row["status_label"] = STATUS_LABELS.get(row.get("status", ""),
                                                row.get("status"))
        return row

    # ------------------------------------------------------------------
    # Transiciones de estado (flujo de cocina)
    # ------------------------------------------------------------------

    def set_status(self, comanda_id: int, status: str) -> dict:
        if status not in STATUSES:
            raise ComandaError(f"Estado inválido: {status}")
        self.db.execute(
            "UPDATE comandas SET status = ?, "
            "updated_at = datetime('now', 'localtime') WHERE id = ?",
            (status, int(comanda_id)),
        )
        payload = self.get_comanda(comanda_id)
        self.bus.comandasChanged.emit()
        return payload
