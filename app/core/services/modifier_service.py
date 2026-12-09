"""Servicio de MODIFICADORES (estilo Loyverse).

Grupos de opciones reutilizables (Tamaño, Salsa, Proteína, Vegetales…)
que se vinculan a productos. Cada partida vendida guarda una INSTANTÁNEA
del modificador elegido (``sale_items.modifiers_json``), de modo que el
ticket y el historial no cambian si el grupo se edita después.

Reglas:
- Un grupo define `min_select` / `max_select` (0 = sin límite) y si es
  obligatorio (`required`).
- Las opciones pueden tener precio extra (`price_delta`, puede ser
  negativo o 0).
- Un grupo puede usarse en varios productos (ej. «Vegetales» en pastas y
  ensaladas).
"""
from __future__ import annotations

import json
from typing import Optional

from app.core.database import Database
from app.core.services.validators import ValidationError
from app.signals import SignalBus


class ModifierService:
    """CRUD de grupos/opciones, vínculo con productos y validación."""

    def __init__(self, db: Database, bus: SignalBus):
        self.db = db
        self.bus = bus

    # ==================================================================
    # Secciones (grupos dentro de un grupo: «Arma tu pasta»)
    # ==================================================================
    def list_sections(self, group_id: int) -> list[dict]:
        rows = self.db.query(
            "SELECT * FROM modifier_sections WHERE group_id = ? ORDER BY sort, id",
            (int(group_id),),
        )
        sections = []
        for row in rows:
            sec = dict(row)
            sec["required"] = bool(sec.get("required"))
            sec["min_select"] = int(sec.get("min_select") or 0)
            sec["max_select"] = int(sec.get("max_select") or 0)
            sec["sort"] = int(sec.get("sort") or 0)
            sec["options"] = self.list_section_options(sec["id"])
            sections.append(sec)
        return sections

    def list_section_options(self, section_id: int) -> list[dict]:
        rows = self.db.query(
            """SELECT m.*, ? AS section_id FROM modifiers m
                 JOIN modifier_section_options so ON so.modifier_id = m.id
                WHERE so.section_id = ?
                ORDER BY m.sort, m.id""",
            (int(section_id), int(section_id)),
        )
        return [self._option_dict(r) for r in rows]

    def create_section(self, group_id: int, name: str, min_select: int = 0,
                       max_select: int = 1, required: bool = False,
                       sort: int = 0) -> int:
        name, min_select, max_select = self._clean_name_limits(
            name, min_select, max_select, "la sección")
        if self.db.one("SELECT id FROM modifier_groups WHERE id = ?",
                       (int(group_id),)) is None:
            raise ValidationError("El grupo no existe.")
        try:
            section_id = self.db.execute(
                """INSERT INTO modifier_sections
                       (group_id, name, min_select, max_select, required, sort)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (int(group_id), name, min_select, max_select,
                 1 if required else 0, int(sort)),
            )
            # Primera sección del grupo: adopta las opciones que no tenían
            # sección (conversión automática de grupos simples).
            count = self.db.one(
                "SELECT COUNT(*) AS n FROM modifier_sections WHERE group_id = ?",
                (int(group_id),))["n"]
            if int(count) == 1:
                self.db.execute(
                    """INSERT OR IGNORE INTO modifier_section_options
                           (section_id, modifier_id)
                       SELECT ?, id FROM modifiers
                        WHERE group_id = ? AND id NOT IN (
                            SELECT modifier_id FROM modifier_section_options)""",
                    (int(section_id), int(group_id)),
                )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise ValidationError(f"Ya existe la sección «{name}» en este grupo.") from exc
            raise
        self.bus.modifiersChanged.emit()
        return int(section_id)

    def update_section(self, section_id: int, name: str, min_select: int,
                       max_select: int, required: bool, sort: int = 0) -> None:
        name, min_select, max_select = self._clean_name_limits(
            name, min_select, max_select, "la sección")
        current = self.db.one(
            "SELECT id, group_id FROM modifier_sections WHERE id = ?",
            (int(section_id),))
        if current is None:
            raise ValidationError("La sección no existe.")
        try:
            self.db.execute(
                """UPDATE modifier_sections
                      SET name = ?, min_select = ?, max_select = ?,
                          required = ?, sort = ?
                    WHERE id = ?""",
                (name, min_select, max_select, 1 if required else 0,
                 int(sort), int(section_id)),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise ValidationError(f"Ya existe la sección «{name}» en este grupo.") from exc
            raise
        self.bus.modifiersChanged.emit()

    def delete_section(self, section_id: int) -> None:
        """Borra la sección; sus opciones quedan SIN sección (regla general)."""
        self.db.execute("DELETE FROM modifier_sections WHERE id = ?",
                        (int(section_id),))
        self.bus.modifiersChanged.emit()

    # ==================================================================
    # Grupos
    # ==================================================================
    def list_groups(self, include_options: bool = True) -> list[dict]:
        rows = self.db.query(
            "SELECT * FROM modifier_groups ORDER BY sort, name COLLATE NOCASE"
        )
        groups = []
        for row in rows:
            group = self._group_dict(row)
            group["option_count"] = int(self.db.one(
                "SELECT COUNT(*) AS n FROM modifiers WHERE group_id = ?",
                (group["id"],))["n"])
            group["section_count"] = int(self.db.one(
                "SELECT COUNT(*) AS n FROM modifier_sections WHERE group_id = ?",
                (group["id"],))["n"])
            group["product_count"] = int(self.db.one(
                "SELECT COUNT(*) AS n FROM product_modifier_groups WHERE group_id = ?",
                (group["id"],))["n"])
            if include_options:
                group["options"] = self.list_options(group["id"])
                group["sections"] = self.list_sections(group["id"])
            groups.append(group)
        return groups

    def get_group(self, group_id: int) -> Optional[dict]:
        row = self.db.one("SELECT * FROM modifier_groups WHERE id = ?", (group_id,))
        if row is None:
            return None
        group = self._group_dict(row)
        group["options"] = self.list_options(group_id)
        return group

    def create_group(self, name: str, min_select: int = 0, max_select: int = 1,
                     required: bool = False, sort: int = 0) -> int:
        name, min_select, max_select = self._clean_group(name, min_select, max_select)
        try:
            group_id = self.db.execute(
                """INSERT INTO modifier_groups (name, min_select, max_select, required, sort)
                   VALUES (?, ?, ?, ?, ?)""",
                (name, min_select, max_select, 1 if required else 0, int(sort)),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise ValidationError(f"Ya existe un grupo llamado «{name}».") from exc
            raise
        self.bus.modifiersChanged.emit()
        return int(group_id)

    def update_group(self, group_id: int, name: str, min_select: int,
                     max_select: int, required: bool, sort: int,
                     active: bool) -> None:
        name, min_select, max_select = self._clean_group(name, min_select, max_select)
        exists = self.db.one("SELECT id FROM modifier_groups WHERE id = ?", (group_id,))
        if exists is None:
            raise ValidationError("El grupo no existe.")
        try:
            self.db.execute(
                """UPDATE modifier_groups
                      SET name = ?, min_select = ?, max_select = ?,
                          required = ?, sort = ?, active = ?
                    WHERE id = ?""",
                (name, min_select, max_select, 1 if required else 0,
                 int(sort), 1 if active else 0, int(group_id)),
            )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise ValidationError(f"Ya existe un grupo llamado «{name}».") from exc
            raise
        self.bus.modifiersChanged.emit()

    def delete_group(self, group_id: int) -> None:
        self.db.execute("DELETE FROM modifier_groups WHERE id = ?", (int(group_id),))
        self.bus.modifiersChanged.emit()

    # ==================================================================
    # Opciones
    # ==================================================================
    def list_options(self, group_id: int) -> list[dict]:
        rows = self.db.query(
            """SELECT m.*, COALESCE(mso.section_id, 0) AS section_id
                 FROM modifiers m
                 LEFT JOIN modifier_section_options mso
                        ON mso.modifier_id = m.id
                WHERE m.group_id = ?
                ORDER BY m.sort, m.id""",
            (int(group_id),),
        )
        return [self._option_dict(row) for row in rows]

    @staticmethod
    def _option_dict(row: dict) -> dict:
        opt = dict(row)
        opt["available"] = bool(opt["available"])
        opt["price_delta"] = float(opt["price_delta"] or 0)
        opt["section_id"] = int(opt.get("section_id") or 0)
        opt["sort"] = int(opt.get("sort") or 0)
        return opt

    def set_option_section(self, option_id: int, section_id: int) -> None:
        """Asigna (o quita con 0) la sección de una opción."""
        option_id = int(option_id)
        if section_id:
            section_id = int(section_id)
            row = self.db.one(
                "SELECT group_id FROM modifier_sections WHERE id = ?",
                (section_id,))
            if row is None:
                raise ValidationError("La sección no existe.")
            opt_group = self.db.one(
                "SELECT group_id FROM modifiers WHERE id = ?", (option_id,))
            if opt_group is None or int(opt_group["group_id"]) != int(row["group_id"]):
                raise ValidationError("La opción y la sección no son del mismo grupo.")
            self.db.execute(
                "INSERT INTO modifier_section_options (section_id, modifier_id) "
                "VALUES (?, ?) "
                "ON CONFLICT(modifier_id) DO UPDATE SET section_id = excluded.section_id",
                (section_id, option_id),
            )
        else:
            self.db.execute(
                "DELETE FROM modifier_section_options WHERE modifier_id = ?",
                (option_id,))
        self.bus.modifiersChanged.emit()

    def save_option(self, group_id: int, name: str, price_delta: float = 0.0,
                    sort: int = 0, option_id: Optional[int] = None,
                    available: bool = True,
                    section_id: Optional[int] = None) -> int:
        """Crea/edita una opción.

        `section_id`: None = no tocar la sección; 0 = quitarla; >0 = mover
        la opción a esa sección.
        """
        name = (name or "").strip()
        if not name:
            raise ValidationError("El nombre de la opción es obligatorio.")
        try:
            price = round(float(price_delta), 2)
        except (TypeError, ValueError) as exc:
            raise ValidationError("El precio extra debe ser un número.") from exc
        if self.db.one("SELECT id FROM modifier_groups WHERE id = ?",
                       (int(group_id),)) is None:
            raise ValidationError("El grupo no existe.")
        try:
            if option_id:
                self.db.execute(
                    """UPDATE modifiers
                          SET name = ?, price_delta = ?, sort = ?, available = ?
                        WHERE id = ? AND group_id = ?""",
                    (name, price, int(sort), 1 if available else 0,
                     int(option_id), int(group_id)),
                )
                result = int(option_id)
            else:
                result = int(self.db.execute(
                    "INSERT INTO modifiers (group_id, name, price_delta, sort) "
                    "VALUES (?, ?, ?, ?)",
                    (int(group_id), name, price, int(sort)),
                ))
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise ValidationError(f"Ya existe la opción «{name}» en este grupo.") from exc
            raise
        if section_id is not None:
            self.set_option_section(result, int(section_id))
        else:
            self.bus.modifiersChanged.emit()
        return result

    def delete_option(self, option_id: int) -> None:
        self.db.execute("DELETE FROM modifiers WHERE id = ?", (int(option_id),))
        self.bus.modifiersChanged.emit()

    # ==================================================================
    # Vínculo grupo ↔ producto
    # ==================================================================
    def groups_for_product(self, product_id: int,
                           only_available: bool = True) -> list[dict]:
        rows = self.db.query(
            """SELECT g.*, pmg.sort AS link_sort
                 FROM modifier_groups g
                 JOIN product_modifier_groups pmg ON pmg.group_id = g.id
                WHERE pmg.product_id = ? AND g.active = 1
                ORDER BY pmg.sort, g.sort, g.name COLLATE NOCASE""",
            (int(product_id),),
        )
        groups = []
        for row in rows:
            group = self._group_dict(row)
            options = self.list_options(group["id"])
            if only_available:
                options = [o for o in options if o["available"]]
            option_by_id = {o["id"]: o for o in options}

            sections = []
            claimed: set[int] = set()
            for sec in self.list_sections(group["id"]):
                sec_options = [o for o in (option_by_id.get(o2["id"])
                                           for o2 in sec["options"])
                               if o is not None]
                claimed.update(o["id"] for o in sec_options)
                sec["options"] = sec_options
                sections.append(sec)
            leftover = [o for o in options if o["id"] not in claimed]
            if leftover or not sections:
                sections.append({
                    "id": 0,
                    "name": "" if sections else group["name"],
                    "min_select": group["min_select"],
                    "max_select": group["max_select"],
                    "required": group["required"],
                    "sort": 0,
                    "options": leftover,
                })
            group["sections"] = sections
            group["options"] = options  # lista plana (compatibilidad)
            groups.append(group)
        return groups

    def product_has_modifiers(self, product_id: int) -> bool:
        row = self.db.one(
            "SELECT 1 AS x FROM product_modifier_groups pmg "
            "JOIN modifier_groups g ON g.id = pmg.group_id AND g.active = 1 "
            "WHERE pmg.product_id = ? LIMIT 1",
            (int(product_id),),
        )
        return row is not None

    def linked_group_ids(self, product_id: int) -> list[int]:
        rows = self.db.query(
            "SELECT group_id FROM product_modifier_groups "
            "WHERE product_id = ? ORDER BY sort",
            (int(product_id),),
        )
        return [int(r["group_id"]) for r in rows]

    def set_product_groups(self, product_id: int, group_ids: list[int]) -> None:
        ordered: list[int] = []
        for raw in group_ids or []:
            gid = int(raw)
            if gid not in ordered:
                ordered.append(gid)
        with self.db.transaction():
            self.db.execute(
                "DELETE FROM product_modifier_groups WHERE product_id = ?",
                (int(product_id),),
            )
            for index, gid in enumerate(ordered):
                self.db.execute(
                    "INSERT INTO product_modifier_groups (product_id, group_id, sort) "
                    "VALUES (?, ?, ?)",
                    (int(product_id), gid, index),
                )
        self.bus.modifiersChanged.emit()

    def set_group_linked(self, product_id: int, group_id: int, linked: bool) -> None:
        ids = self.linked_group_ids(product_id)
        gid = int(group_id)
        if linked and gid not in ids:
            ids.append(gid)
        elif not linked and gid in ids:
            ids = [i for i in ids if i != gid]
        self.set_product_groups(product_id, ids)

    def products_with_link_state(self, group_id: int) -> list[dict]:
        rows = self.db.query(
            """SELECT p.id, p.name,
                      (SELECT COUNT(*) FROM product_modifier_groups l
                        WHERE l.product_id = p.id AND l.group_id = ?) AS linked
                 FROM products p ORDER BY p.name COLLATE NOCASE""",
            (int(group_id),),
        )
        return [{"id": int(r["id"]), "name": r["name"],
                 "linked": bool(r["linked"])} for r in rows]

    # ==================================================================
    # Validación y cálculo de una selección
    # ==================================================================
    @staticmethod
    def _normalize_quantities(selected_ids) -> dict[int, int]:
        """Normaliza la elección a {modifier_id: unidades}.

        Acepta un diccionario {id: unidades} (lo que manda la pantalla) o
        una lista de ids (cada id vale 1 unidad). Cada opción se elige por
        UNIDADES: 1 fettuccine, 2 fettuccine, etc.
        """
        if isinstance(selected_ids, dict):
            raw_items = list(selected_ids.items())
        else:
            raw_items = [(raw, 1) for raw in (selected_ids or [])]
        quantities: dict[int, int] = {}
        for raw_id, raw_qty in raw_items:
            try:
                option_id = int(raw_id)
                qty = int(raw_qty)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Selección inválida.") from exc
            if qty <= 0:
                continue                      # 0 unidades = no elegida
            if qty > 99:
                raise ValidationError("Máximo 99 unidades por opción.")
            quantities[option_id] = quantities.get(option_id, 0) + qty
        return quantities

    def validate_selection(self, groups: list[dict],
                           selected_ids) -> list[dict]:
        """Valida la elección contra los grupos y devuelve la instantánea.

        `groups`: salida de :meth:`groups_for_product`.
        `selected_ids`: {modifier_id: unidades} o lista de ids (1 unidad).
        """
        quantities = self._normalize_quantities(selected_ids)

        known = {o["id"] for g in groups for o in g["options"]}
        unknown = [i for i in quantities if i not in known]
        if unknown:
            raise ValidationError("Hay opciones que no pertenecen a este producto.")

        snapshot: list[dict] = []
        for group in groups:
            sections = group.get("sections") or []
            # Grupos sin secciones: una única regla (la del grupo)
            if not sections:
                sections = [{
                    "id": 0,
                    "name": group["name"],
                    "min_select": group.get("min_select", 0),
                    "max_select": group.get("max_select", 0),
                    "required": group.get("required", False),
                    "options": group["options"],
                }]
            for section in sections:
                options = {o["id"]: o for o in section["options"]}
                chosen = [(options[i], q) for i, q in quantities.items()
                          if i in options]
                count = sum(q for _opt, q in chosen)   # se cuentan UNIDADES
                min_sel = int(section.get("min_select") or 0)
                max_sel = int(section.get("max_select") or 0)
                required = bool(section.get("required")) or min_sel > 0
                minimum = max(1, min_sel) if required else min_sel
                label = section.get("name") or group["name"]
                if count < minimum:
                    raise ValidationError(
                        f"El grupo «{label}» requiere al menos {minimum} "
                        f"unidad(es).")
                if max_sel and count > max_sel:
                    raise ValidationError(
                        f"El grupo «{label}» permite máximo {max_sel} "
                        f"unidad(es).")
                for opt, qty in chosen:
                    snapshot.append({
                        "group_id": group["id"],
                        "section_id": int(section.get("id") or 0),
                        "group": label,
                        "modifier_id": opt["id"],
                        "option": opt["name"],
                        "qty": int(qty),
                        "price_delta": round(float(opt.get("price_delta") or 0), 2),
                    })
        return snapshot

    def selection_total(self, snapshot: list[dict]) -> float:
        """Calcula extras sin alterar el precio de productos normales.

        En «Arma tu pasta», las opciones normales están incluidas en el precio
        base; las opciones premium (price_delta > 0) se cobran siempre,
        independientemente de cuántas opciones normales se hayan elegido.
        Los demás grupos conservan el cálculo histórico por unidad.
        """
        group_names: dict[int, str] = {}
        total = 0.0
        for item in snapshot or []:
            try:
                group_id = int(item.get("group_id") or 0)
                qty = int(item.get("qty") or 1)
                delta = float(item.get("price_delta") or 0)
            except (TypeError, ValueError):
                continue
            if group_id not in group_names:
                row = self.db.one(
                    "SELECT name FROM modifier_groups WHERE id = ?",
                    (group_id,))
                group_names[group_id] = (
                    str(row["name"]).strip().casefold() if row else "")
            if group_names[group_id] == "arma tu pasta":
                if delta > 0:
                    total += delta * qty
            else:
                total += delta * qty
        return round(total, 2)

    @staticmethod
    def selection_text(snapshot: list[dict]) -> str:
        """«Tamaño: Familiar · Pasta: Fettuccine ×2» (para carrito y cocina)."""
        parts = []
        for s in snapshot:
            qty = int(s.get("qty") or 1)
            label = f"{s['group']}: {s['option']}"
            parts.append(f"{label} ×{qty}" if qty > 1 else label)
        return " · ".join(parts)

    @staticmethod
    def snapshot_from_json(modifiers_json) -> list[dict]:
        try:
            data = json.loads(modifiers_json or "[]")
        except (TypeError, json.JSONDecodeError):
            return []
        return data if isinstance(data, list) else []

    # ==================================================================
    # Ejemplo precargado: «Arma tu pasta»
    # ==================================================================
    # Precios que traían los insumos de ejemplo en la versión anterior. Si la
    # opción sigue con ese precio (nadie lo editó), se pasa a 0 porque los
    # insumos ahora se eligen por unidades y no cambian el precio.
    _LEGACY_INGREDIENT_PRICES = {
        "alfredo con champiñones": 15.0, "alfredo de ajo": 10.0,
        "salchicha italiana": 15.0,
        "parmesano": 10.0, "extra queso": 15.0,
        "ajo tostado": 8.0, "aceite de oliva": 5.0,
    }

    def seed_example(self) -> dict:
        """Crea «Arma tu pasta» como UN solo grupo con secciones (idempotente).

        Si la instalación conserva los 6 grupos sueltos de la versión
        anterior (Tamaño, Pasta, …) y no los editaste, se fusionan en el
        grupo único. Los grupos con cambios propios se dejan intactos.
        """
        spec = [
            ("Salsa", 1, 1, True, 10,
             [("Alfredo", 0.0), ("Pesto", 0.0), ("Boloñesa", 0.0),
              ("Alfredo con champiñones", 0.0), ("Alfredo de ajo", 0.0)]),
            ("Proteína", 1, 1, True, 20,
             [("Pollo", 0.0), ("Camarón", 25.0), ("Champiñones", 0.0),
              ("Salchicha italiana", 0.0), ("Sin proteína", 0.0)]),
            ("Vegetales", 0, 0, False, 30,
             [("Brócoli", 0.0), ("Pimiento morrón", 0.0), ("Espinaca", 0.0),
              ("Cebolla caramelizada", 0.0), ("Champiñón", 0.0),
              ("Jitomate cherry", 0.0)]),
            ("Aderezo (Aparte)", 0, 0, False, 40,
             [("Parmesano", 0.0), ("Extra queso", 0.0), ("Ajo tostado", 0.0),
              ("Pimienta", 0.0), ("Aceite de oliva", 0.0)]),
        ]
        # Grupos sueltos de la configuración anterior: se reconocen solo
        # para retirar duplicados de ejemplo que no hayan sido modificados.
        legacy_standalone = [
            ("Tamaño", [("Individual", 0.0), ("Para compartir", 60.0),
                        ("Familiar", 110.0)]),
            ("Pasta", [("Fettuccine", 0.0), ("Espagueti", 0.0),
                       ("Penne", 0.0), ("Fusilli", 0.0)]),
        ]

        # Producto «Arma tu pasta» en la categoría «Pastas»
        cat = self.db.one(
            "SELECT id FROM categories WHERE name = 'Pastas' COLLATE NOCASE")
        if cat:
            category_id = int(cat["id"])
        else:
            category_id = int(self.db.execute(
                "INSERT INTO categories (name, sort) VALUES ('Pastas', 50)"))
        product = self.db.one(
            "SELECT id FROM products WHERE name = 'Arma tu pasta' COLLATE NOCASE")
        if product:
            product_id = int(product["id"])
            product_created = False
        else:
            product_id = int(self.db.execute(
                "INSERT INTO products (name, price, category_id, available) "
                "VALUES ('Arma tu pasta', 95.0, ?, 1)", (category_id,)))
            product_created = True

        # ¿Quedan los 6 grupos sueltos de la versión anterior sin editar?
        # (mismos nombres y mismas opciones semilla) → se fusionan al grupo único
        legacy_removed = 0
        legacy_cleanup = [
            (name, options, min_s, max_s, required)
            for name, min_s, max_s, required, _sort, options in spec
        ] + [
            ("Tamaño", legacy_standalone[0][1], 1, 1, True),
            ("Pasta", legacy_standalone[1][1], 0, 1, False),
        ]
        for name, options, expected_min, expected_max, expected_required in legacy_cleanup:
            row = self.db.one(
                "SELECT id FROM modifier_groups WHERE name = ? COLLATE NOCASE",
                (name,))
            if row is None:
                continue
            gid = int(row["id"])
            linked = [int(r["product_id"]) for r in self.db.query(
                "SELECT product_id FROM product_modifier_groups WHERE group_id = ?",
                (gid,))]
            current_options = self.list_options(gid)
            actual_prices = {
                o["name"].lower(): round(float(o.get("price_delta") or 0), 2)
                for o in current_options
            }
            expected_prices = {
                name.lower(): round(float(price), 2) for name, price in options
            }
            group_rules_match = (
                int(self.db.one(
                    "SELECT min_select FROM modifier_groups WHERE id = ?",
                    (gid,))["min_select"] or 0) == expected_min
                and int(self.db.one(
                    "SELECT max_select FROM modifier_groups WHERE id = ?",
                    (gid,))["max_select"] or 0) == expected_max
                and bool(self.db.one(
                    "SELECT required FROM modifier_groups WHERE id = ?",
                    (gid,))["required"]) is expected_required)
            untouched = (actual_prices == expected_prices
                         and group_rules_match
                         and all(pid == product_id for pid in linked))
            if untouched:
                self.delete_group(gid)
                legacy_removed += 1

        # Grupo único «Arma tu pasta» con una sección por bloque
        row = self.db.one(
            "SELECT id FROM modifier_groups WHERE name = 'Arma tu pasta' COLLATE NOCASE")
        if row:
            group_id = int(row["id"])
            groups_created = 0
        else:
            group_id = self.create_group("Arma tu pasta", 0, 0, False, 10)
            groups_created = 1

        options_created = 0
        sections_created = 0
        existing = {o["name"].lower(): o for o in self.list_options(group_id)}
        for name, min_s, max_s, required, sort, options in spec:
            sec = self.db.one(
                "SELECT id FROM modifier_sections WHERE group_id = ? AND name = ? COLLATE NOCASE",
                (group_id, name))
            if sec:
                section_id = int(sec["id"])
            else:
                section_id = self.create_section(group_id, name, min_s,
                                                 max_s, required, sort)
                sections_created += 1
            for opt_name, price in options:
                key = opt_name.lower()
                if key in existing:
                    opt = existing[key]
                    # Insumo de ejemplo con el precio viejo: se pasa a 0
                    # (los insumos se eligen por UNIDADES, no por precio).
                    current_price = float(opt.get("price_delta") or 0)
                    legacy_price = self._LEGACY_INGREDIENT_PRICES.get(key)
                    if key == "camarón" and price > 0 and current_price == 0:
                        # Actualiza instalaciones existentes al precio premium
                        # sin sobrescribir un precio que el negocio ya editó.
                        self.save_option(group_id, opt["name"], price, sort=sort,
                                         option_id=opt["id"],
                                         available=bool(opt.get("available", True)))
                    elif (price == 0 and legacy_price is not None
                          and current_price == legacy_price):
                        self.save_option(group_id, opt["name"], 0.0, sort=sort,
                                         option_id=opt["id"],
                                         available=bool(opt.get("available", True)))
                    # Asegura que la opción quede en su sección
                    self.set_option_section(opt["id"], section_id)
                    continue
                new_id = self.save_option(group_id, opt_name, price,
                                          sort=sort, section_id=section_id)
                existing[key] = {"id": new_id}
                options_created += 1

        # Migra Tamaño/Pasta de la versión anterior solo si siguen intactas.
        # Si el negocio personalizó esas secciones, no se elimina su información.
        legacy_sections = {
            "tamaño": (
                {"individual": 0.0, "para compartir": 60.0, "familiar": 110.0},
                1, 1, True),
            "pasta": (
                {"fettuccine": 0.0, "espagueti": 0.0,
                 "penne": 0.0, "fusilli": 0.0},
                0, 1, False),
        }
        for old_section in self.list_sections(group_id):
            legacy = legacy_sections.get(old_section["name"].strip().casefold())
            if legacy is None:
                continue
            expected, min_select, max_select, required = legacy
            actual = {o["name"].strip().casefold():
                      round(float(o.get("price_delta") or 0), 2)
                      for o in old_section["options"]}
            unchanged_rules = (
                int(old_section.get("min_select") or 0) == min_select
                and int(old_section.get("max_select") or 0) == max_select
                and bool(old_section.get("required")) is required)
            if actual == expected and unchanged_rules:
                for option in old_section["options"]:
                    self.delete_option(option["id"])
                self.delete_section(old_section["id"])

        self.set_product_groups(product_id, [group_id])
        self.bus.productsChanged.emit()
        return {"groups_created": groups_created,
                "sections_created": sections_created,
                "options_created": options_created,
                "legacy_groups_removed": legacy_removed,
                "product_id": product_id,
                "product_created": product_created}

    def seed_defaults(self, force: bool = False) -> dict:
        """Crea los modificadores de EJEMPLO (el usuario puede editarlos).

        Sin `force` solo actúa en una instalación vacía (primer arranque).
        Con `force` el usuario los pide desde la pantalla Modificadores;
        nunca duplica los que ya existen (se buscan por nombre).
        """
        if not force:
            has_products = self.db.one("SELECT 1 AS x FROM products LIMIT 1")
            has_groups = self.db.one(
                "SELECT 1 AS x FROM modifier_groups LIMIT 1")
            if has_products or has_groups:
                return {"created": False, "default_groups": 0}

        out = self.seed_example()

        # Grupos simples de ejemplo (sin secciones), para que se vea que
        # también se puede usar un grupo plano en cualquier producto.
        simple = [
            ("Término de la carne", 1, 1, True, 20,
             [("Raro", 0.0), ("Tres cuartos", 0.0), ("Bien cocido", 0.0)]),
            ("Extras", 0, 0, False, 30,
             [("Queso extra", 15.0), ("Tocino", 20.0), ("Aguacate", 20.0),
              ("Sin cebolla", 0.0)]),
        ]
        created = 0
        for name, min_s, max_s, required, sort, options in simple:
            if self.db.one(
                    "SELECT id FROM modifier_groups WHERE name = ? COLLATE NOCASE",
                    (name,)) is not None:
                continue
            gid = self.create_group(name, min_s, max_s, required, sort)
            for index, (option, price) in enumerate(options):
                self.save_option(gid, option, price, sort=index * 10)
            created += 1
        return {**out, "created": True, "default_groups": created}

    # ==================================================================
    # Internos
    # ==================================================================
    @staticmethod
    def _group_dict(row: dict) -> dict:
        group = dict(row)
        group["required"] = bool(group.get("required"))
        group["active"] = bool(group.get("active"))
        group["min_select"] = int(group.get("min_select") or 0)
        group["max_select"] = int(group.get("max_select") or 0)
        group["sort"] = int(group.get("sort") or 0)
        return group

    @staticmethod
    def _clean_name_limits(name: str, min_select, max_select,
                           label: str = "la sección"):
        """Valida nombre y límites (compartido por grupos y secciones)."""
        name = (name or "").strip()
        if not name:
            raise ValidationError(f"El nombre de {label} es obligatorio.")
        try:
            min_select = int(min_select)
            max_select = int(max_select)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Los límites deben ser números enteros.") from exc
        if min_select < 0 or max_select < 0:
            raise ValidationError("Los límites no pueden ser negativos.")
        if max_select and min_select > max_select:
            raise ValidationError("El mínimo no puede ser mayor que el máximo.")
        return name, min_select, max_select

    @staticmethod
    def _clean_group(name: str, min_select, max_select):
        return ModifierService._clean_name_limits(
            name, min_select, max_select, "el grupo")
