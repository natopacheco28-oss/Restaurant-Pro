"""Pruebas de modificadores («Arma tu pasta», estilo Loyverse).

Cubre: servicio de grupos/opciones, validación de selección, vínculo con
productos, guardado en la venta (modifiers_json), impresión en ticket y
comanda de cocina con los modificadores.
"""
from __future__ import annotations

import json

import pytest

from app.core.services.catalog_service import CatalogService
from app.core.services.comanda_service import ComandaService
from app.core.services.modifier_service import ModifierService
from app.core.services.sales_service import SalesService
from app.core.services.validators import ValidationError
from app.printing.ticket_builder import build_ticket_text


@pytest.fixture()
def modifiers(db, bus):
    return ModifierService(db, bus)


@pytest.fixture()
def catalog(db, bus):
    return CatalogService(db, bus)


@pytest.fixture()
def sales(db, bus, settings):
    return SalesService(db, bus, settings)


@pytest.fixture()
def comandas(db, bus):
    return ComandaService(db, bus)


def _group(modifiers, name, options, min_select=0, max_select=1,
           required=False):
    gid = modifiers.create_group(name, min_select, max_select, required, 0)
    ids = [modifiers.save_option(gid, opt, price, sort=i)
           for i, (opt, price) in enumerate(options)]
    return gid, ids


class TestModifierGroups:
    def test_create_and_list(self, modifiers):
        gid = modifiers.create_group("Salsa", 1, 1, True, 10)
        modifiers.save_option(gid, "Pesto", 0)
        modifiers.save_option(gid, "Alfredo", 15)
        group = [g for g in modifiers.list_groups() if g["name"] == "Salsa"][0]
        assert group["required"] is True
        assert [o["name"] for o in group["options"]] == ["Pesto", "Alfredo"]
        assert group["options"][1]["price_delta"] == 15.0

    def test_duplicate_group_rejected(self, modifiers):
        modifiers.create_group("Salsa")
        with pytest.raises(ValidationError):
            modifiers.create_group("salsa")  # sin distinguir mayúsculas

    def test_duplicate_option_rejected(self, modifiers):
        gid = modifiers.create_group("Salsa")
        modifiers.save_option(gid, "Pesto", 0)
        with pytest.raises(ValidationError):
            modifiers.save_option(gid, "Pesto", 5)

    def test_invalid_limits_rejected(self, modifiers):
        with pytest.raises(ValidationError):
            modifiers.create_group("X", 3, 1, False)   # min > max
        with pytest.raises(ValidationError):
            modifiers.create_group("Y", -1, 1, False)

    def test_delete_group_cascades_options(self, modifiers):
        gid, _ = _group(modifiers, "Temporal", [("A", 0), ("B", 5)])
        modifiers.delete_group(gid)
        assert modifiers.get_group(gid) is None
        assert modifiers.list_options(gid) == []


class TestSelection:
    def test_required_enforced(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        g1, [individual, familiar] = _group(
            modifiers, "Tamaño", [("Individual", 0), ("Familiar", 110)],
            1, 1, True)
        modifiers.set_product_groups(pid, [g1])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, [])
        snap = modifiers.validate_selection(groups, [familiar])
        assert modifiers.selection_total(snap) == 110.0

    def test_max_select_enforced(self, modifiers, catalog):
        pid = catalog.add_product("Ensalada", 70)
        gid, ids = _group(
            modifiers, "Vegetales",
            [("Brócoli", 0), ("Espinaca", 0), ("Pimiento", 0), ("Champiñón", 0)],
            0, 2, False)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, ids[:3])
        snap = modifiers.validate_selection(groups, ids[:2])
        assert len(snap) == 2

    def test_unknown_modifier_rejected(self, modifiers, catalog):
        pid = catalog.add_product("Ensalada", 70)
        gid, ids = _group(modifiers, "Vegetales", [("Brócoli", 0)], 0, 3, False)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, [9999])

    def test_snapshot_shape(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, ids = _group(modifiers, "Salsa", [("Pesto", 10)], 1, 1, True)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        snap = modifiers.validate_selection(groups, ids)
        assert snap == [{"group_id": gid, "section_id": 0, "group": "Salsa",
                         "modifier_id": ids[0], "option": "Pesto", "qty": 1,
                         "price_delta": 10.0}]
        assert modifiers.selection_text(snap) == "Salsa: Pesto"


class TestProductLink:
    def test_link_and_unlink(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, _ = _group(modifiers, "Tamaño", [("Individual", 0)], 1, 1, True)
        assert modifiers.product_has_modifiers(pid) is False
        modifiers.set_product_groups(pid, [gid])
        assert modifiers.product_has_modifiers(pid) is True
        assert modifiers.linked_group_ids(pid) == [gid]
        modifiers.set_group_linked(pid, gid, False)
        assert modifiers.product_has_modifiers(pid) is False


class TestCheckout:
    def test_modifiers_saved_in_sale_items(self, modifiers, catalog, sales):
        pid = catalog.add_product("Arma tu pasta", 95)
        g_size, [individual, familiar] = _group(
            modifiers, "Tamaño", [("Individual", 0), ("Familiar", 110)],
            1, 1, True)
        g_salsa, [pesto] = _group(modifiers, "Salsa", [("Pesto", 0)],
                                  1, 1, True)
        modifiers.set_product_groups(pid, [g_size, g_salsa])
        sales.open_session(0)

        groups = modifiers.groups_for_product(pid)
        snap = modifiers.validate_selection(groups, [familiar, pesto])
        unit = 95 + modifiers.selection_total(snap)
        result = sales.checkout(
            [{"product_id": pid, "name": "Arma tu pasta", "unit_price": unit,
              "quantity": 1, "note": "sin picante", "modifiers": snap}],
            "mesa", "efectivo")
        item = result["items"][0]
        assert item["unit_price"] == 205.0
        saved = json.loads(item["modifiers_json"])
        assert [m["option"] for m in saved] == ["Familiar", "Pesto"]
        assert saved[0]["price_delta"] == 110.0

    def test_item_without_modifiers_still_works(self, catalog, sales):
        pid = catalog.add_product("Café", 30)
        sales.open_session(0)
        result = sales.checkout(
            [{"product_id": pid, "name": "Café", "unit_price": 30,
              "quantity": 1, "note": ""}],
            "llevar", "efectivo")
        assert json.loads(result["items"][0]["modifiers_json"]) == []


class TestKitchenAndTicket:
    def test_comanda_items_carry_modifiers(self, comandas):
        created = comandas.create_comanda(
            [{"product_id": 1, "name": "Arma tu pasta", "qty": 2,
              "note": "bien cocida",
              "modifiers": ["Tamaño: Familiar", "Salsa: Pesto"]}],
            waiter="Ana")
        item = created["items"][0]
        assert item["modifiers"] == ["Tamaño: Familiar", "Salsa: Pesto"]
        assert "Tamaño: Familiar" in created["items_text"]
        assert "Salsa: Pesto" in created["items_text"]
        assert "bien cocida" in created["items_text"]

    def test_ticket_prints_modifiers(self, settings):
        sale = {"folio": 7, "datetime": "2026-12-07 12:00:00",
                "order_type": "mesa", "payment_method": "efectivo",
                "subtotal": 205.0, "discount": 0, "tax": 0, "tip": 0,
                "total": 205.0, "paid": 205.0, "change": 0.0,
                "waiter": "", "customer": ""}
        items = [{
            "product_name": "Arma tu pasta", "unit_price": 205.0,
            "quantity": 1, "note": "sin picante",
            "modifiers_json": json.dumps([
                {"group": "Tamaño", "option": "Familiar", "price_delta": 110.0},
                {"group": "Salsa", "option": "Pesto", "price_delta": 0.0},
            ], ensure_ascii=False),
        }]
        text = build_ticket_text(sale, items, settings, width=48)
        assert "Tamaño: Familiar" in text
        assert "Salsa: Pesto" in text
        assert "+110" in text or "+$110" in text
        assert "sin picante" in text

    def test_ticket_prints_units(self, settings):
        sale = {"folio": 8, "datetime": "2026-12-07 12:00:00",
                "order_type": "mesa", "payment_method": "efectivo",
                "subtotal": 95.0, "discount": 0, "tax": 0, "tip": 0,
                "total": 95.0, "paid": 95.0, "change": 0.0,
                "waiter": "", "customer": ""}
        items = [{
            "product_name": "Arma tu pasta", "unit_price": 95.0,
            "quantity": 1, "note": "",
            "modifiers_json": json.dumps([
                {"group": "Pasta", "option": "Fettuccine", "qty": 2,
                 "price_delta": 0.0},
            ], ensure_ascii=False),
        }]
        text = build_ticket_text(sale, items, settings, width=48)
        assert "Pasta: Fettuccine ×2" in text


class TestSections:
    def test_required_section_missing_rejected(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid = modifiers.create_group("Arma tu pasta")
        sec = modifiers.create_section(gid, "Salsa", 1, 1, True)
        pesto = modifiers.save_option(gid, "Pesto", 0, section_id=sec)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, [])
        snap = modifiers.validate_selection(groups, [pesto])
        assert snap == [{"group_id": gid, "section_id": sec, "group": "Salsa",
                         "modifier_id": pesto, "option": "Pesto", "qty": 1,
                         "price_delta": 0.0}]

    def test_section_max_enforced(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid = modifiers.create_group("Arma tu pasta")
        sec = modifiers.create_section(gid, "Vegetales", 0, 1, False)
        ids = [modifiers.save_option(gid, name, 0, section_id=sec)
               for name in ("Brócoli", "Espinaca")]
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, ids)
        assert len(modifiers.validate_selection(groups, ids[:1])) == 1

    def test_orphan_options_use_group_rule(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, ids = _group(modifiers, "Salsa", [("Pesto", 0), ("Alfredo", 5)],
                          1, 1, True)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, [])
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, ids)
        snap = modifiers.validate_selection(groups, ids[1:])
        assert snap[0]["section_id"] == 0
        assert snap[0]["group"] == "Salsa"

    def test_fold_untouched_legacy_groups(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        g_old, _ = _group(modifiers, "Tamaño",
                          [("Individual", 0), ("Para compartir", 60),
                           ("Familiar", 110)], 1, 1, True)
        modifiers.set_product_groups(pid, [g_old])
        result = modifiers.seed_example()
        assert result["legacy_groups_removed"] == 1
        assert modifiers.get_group(g_old) is None
        names = [g["name"] for g in modifiers.list_groups()]
        assert names == ["Arma tu pasta"]


class TestUnits:
    """Los insumos se eligen por UNIDADES (1 fettuccine, 2 fettuccine…)."""

    def test_quantity_is_kept_and_priced(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, [fettuccine, penne] = _group(
            modifiers, "Pasta", [("Fettuccine", 10), ("Penne", 0)], 0, 0, False)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        snap = modifiers.validate_selection(groups, {fettuccine: 2})
        assert len(snap) == 1
        assert snap[0]["qty"] == 2
        assert modifiers.selection_total(snap) == 20.0
        assert modifiers.selection_text(snap) == "Pasta: Fettuccine ×2"

    def test_list_counts_as_one_unit_each(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, [fettuccine, penne] = _group(
            modifiers, "Pasta", [("Fettuccine", 0), ("Penne", 0)], 0, 3, False)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        assert [s["qty"] for s in modifiers.validate_selection(
            groups, [fettuccine, fettuccine, penne])] == [2, 1]

    def test_max_counts_units(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, [fettuccine] = _group(modifiers, "Pasta", [("Fettuccine", 0)], 0, 2, False)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        assert modifiers.validate_selection(groups, {fettuccine: 2})[0]["qty"] == 2
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, {fettuccine: 3})

    def test_zero_units_does_not_count(self, modifiers, catalog):
        pid = catalog.add_product("Arma tu pasta", 95)
        gid, [pesto] = _group(modifiers, "Salsa", [("Pesto", 0)], 1, 1, True)
        modifiers.set_product_groups(pid, [gid])
        groups = modifiers.groups_for_product(pid)
        with pytest.raises(ValidationError):
            modifiers.validate_selection(groups, {pesto: 0})

    def test_seed_ingredients_have_no_price(self, modifiers):
        modifiers.seed_example()
        group = [g for g in modifiers.list_groups()
                 if g["name"] == "Arma tu pasta"][0]
        assert [s["name"] for s in group["sections"]] == [
            "Salsa", "Proteína", "Vegetales", "Aderezo (Aparte)"]
        for section in group["sections"]:
            for option in section["options"]:
                if option["name"] == "Camarón":
                    assert option["price_delta"] == 25.0
                else:
                    assert option["price_delta"] == 0.0

    def test_seed_resets_old_demo_prices(self, modifiers):
        modifiers.seed_example()
        group = [g for g in modifiers.list_groups()
                 if g["name"] == "Arma tu pasta"][0]
        camaron = [o for s in group["sections"] for o in s["options"]
                   if o["name"] == "Camarón"][0]
        modifiers.save_option(group["id"], "Camarón", 32.0,
                              option_id=camaron["id"])
        modifiers.seed_example()
        group = [g for g in modifiers.list_groups()
                 if g["name"] == "Arma tu pasta"][0]
        camaron = [o for s in group["sections"] for o in s["options"]
                   if o["name"] == "Camarón"][0]
        assert camaron["price_delta"] == 32.0


class TestPastaPricing:
    def test_four_included_options_and_premium_are_priced_independently(
            self, modifiers, catalog):
        modifiers.seed_example()
        product = [p for p in catalog.list_products()
                   if p["name"] == "Arma tu pasta"][0]
        groups = modifiers.groups_for_product(product["id"])
        by_section = {
            section["name"]: {o["name"]: o["id"] for o in section["options"]}
            for group in groups for section in group["sections"]
        }
        selected = [
            by_section["Salsa"]["Pesto"],
            by_section["Proteína"]["Camarón"],
            by_section["Vegetales"]["Brócoli"],
            by_section["Vegetales"]["Espinaca"],
            by_section["Vegetales"]["Pimiento morrón"],
            by_section["Aderezo (Aparte)"]["Parmesano"],
        ]
        snapshot = modifiers.validate_selection(groups, selected)
        assert modifiers.selection_total(snapshot) == 25.0
        assert float(product["price"]) + modifiers.selection_total(snapshot) == 120.0

    def test_normal_products_keep_historical_modifier_pricing(
            self, modifiers, catalog):
        product_id = catalog.add_product("Ensalada", 70)
        group_id, [extra] = _group(
            modifiers, "Extras de ensalada", [("Aguacate", 20.0)], 0, 0, False)
        modifiers.set_product_groups(product_id, [group_id])
        groups = modifiers.groups_for_product(product_id)
        snapshot = modifiers.validate_selection(groups, [extra])
        assert modifiers.selection_total(snapshot) == 20.0


class TestSeedExample:
    def test_seed_is_idempotent(self, modifiers, catalog):
        first = modifiers.seed_example()
        assert first["product_created"] is True
        second = modifiers.seed_example()
        assert second["groups_created"] == 0
        assert second["sections_created"] == 0
        assert second["options_created"] == 0
        groups = modifiers.list_groups()
        assert [g["name"] for g in groups] == ["Arma tu pasta"]
        group = groups[0]
        assert [s["name"] for s in group["sections"]] == [
            "Salsa", "Proteína", "Vegetales", "Aderezo (Aparte)"]
        assert all(o["section_id"] != 0 for o in group["options"])
        assert group["sections"][0]["required"] is True
        assert group["sections"][0]["max_select"] == 1
        product = catalog.get_product(first["product_id"])
        assert product["name"] == "Arma tu pasta"
        assert modifiers.linked_group_ids(first["product_id"]) == [group["id"]]
        assert modifiers.product_has_modifiers(first["product_id"])

    def test_seed_defaults_creates_examples_once(self, modifiers):
        first = modifiers.seed_defaults()
        assert first["created"] is True
        assert first["default_groups"] == 2
        names = [g["name"] for g in modifiers.list_groups()]
        assert names == ["Arma tu pasta", "Término de la carne", "Extras"]
        assert [o["name"] for o in modifiers.list_groups()[1]["options"]] == [
            "Raro", "Tres cuartos", "Bien cocido"]
        second = modifiers.seed_defaults()
        assert second["created"] is False
        assert len(modifiers.list_groups()) == 3

    def test_seed_defaults_respects_user_data(self, modifiers):
        _group(modifiers, "Salsas de la casa", [("Pesto", 0)])
        result = modifiers.seed_defaults()
        assert result["created"] is False
        assert [g["name"] for g in modifiers.list_groups()] == [
            "Salsas de la casa"]

    def test_seed_defaults_forced_keeps_user_groups(self, modifiers):
        own, _ = _group(modifiers, "Salsas de la casa", [("Pesto", 0)])
        result = modifiers.seed_defaults(force=True)
        assert result["created"] is True
        names = [g["name"] for g in modifiers.list_groups()]
        assert "Salsas de la casa" in names
        assert ["Arma tu pasta", "Término de la carne", "Extras"] == [
            n for n in names if n != "Salsas de la casa"]
        assert modifiers.get_group(own) is not None
        again = modifiers.seed_defaults(force=True)
        assert again["default_groups"] == 0

    def test_seeded_product_is_sellable(self, modifiers, catalog, sales, settings):
        settings.set("ticket.tax_rate", 0)
        modifiers.seed_example()
        product = [p for p in catalog.list_products()
                   if p["name"] == "Arma tu pasta"][0]
        groups = modifiers.groups_for_product(product["id"])
        ids = []
        for g in groups:
            for sec in g["sections"]:
                if sec["required"] or sec["min_select"] > 0:
                    ids.append(sec["options"][0]["id"])
        sales.open_session(0)
        snap = modifiers.validate_selection(groups, ids)
        unit = float(product["price"]) + modifiers.selection_total(snap)
        assert all(s["section_id"] != 0 for s in snap)
        result = sales.checkout(
            [{"product_id": product["id"], "name": product["name"],
              "unit_price": unit, "quantity": 1, "note": "", "modifiers": snap}],
            "mesa", "efectivo")
        assert result["sale"]["total"] == pytest.approx(unit)
