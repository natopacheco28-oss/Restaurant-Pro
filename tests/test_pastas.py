"""Pruebas del nuevo módulo de categorías y opciones de pastas."""
import json
import pytest
from app.core.services.pasta_service import PastaService
from app.core.services.catalog_service import CatalogService
from app.core.services.sales_service import SalesService
from app.core.services.validators import ValidationError

@pytest.fixture()
def pastas(db,bus): return PastaService(db,bus)
@pytest.fixture()
def catalog(db,bus): return CatalogService(db,bus)
@pytest.fixture()
def sales(db,bus,settings): return SalesService(db,bus,settings)

def test_defaults_and_seed_idempotency(pastas):
    first=pastas.ensure_defaults(); second=pastas.ensure_defaults()
    cats=pastas.list_categories()
    assert [c["name"] for c in cats]==["Pasta","Sabor","Aderezos","Proteínas","Vegetales"]
    assert second["initialized"] is False
    assert next(o for c in cats for o in c["options"] if o["name"]=="Camarón")["price"]==25

def test_category_and_option_crud(pastas):
    cid=pastas.create_category("Quesos","multiple",False)
    oid=pastas.save_option(cid,"Mozzarella",12.5)
    pastas.save_option(cid,"Mozzarella fresca",14,option_id=oid)
    option=next(o for c in pastas.list_categories() if c["id"]==cid for o in c["options"])
    assert option["name"]=="Mozzarella fresca" and option["price"]==14
    pastas.delete_option(oid); pastas.delete_category(cid)
    assert all(c["id"]!=cid for c in pastas.list_categories())

def test_selection_rules_and_premium_price(pastas):
    pastas.ensure_defaults()
    cats={c["name"]:c for c in pastas.list_categories(active_only=True,available_only=True)}
    ids=[]
    for name,option in [("Pasta","Fettuccine"),("Sabor","Alfredo"),("Proteínas","Camarón"),("Vegetales","Brócoli")]:
        ids.append(next(o["id"] for o in cats[name]["options"] if o["name"]==option))
    snap=pastas.validate_selection(ids)
    assert pastas.selection_total(snap)==25
    with pytest.raises(ValidationError,match="Pasta"): pastas.validate_selection([ids[1]])
    penne=next(o["id"] for o in cats["Pasta"]["options"] if o["name"]=="Penne")
    with pytest.raises(ValidationError,match="máximo 1|una sola"): pastas.validate_selection(ids+[penne])


def test_custom_minimum_and_maximum_selection(pastas):
    pastas.ensure_defaults()
    cid = pastas.create_category("Toppings", "multiple", False, min_select=1, max_select=2)
    first = pastas.save_option(cid, "Queso", 5)
    second = pastas.save_option(cid, "Aceituna", 2)
    third = pastas.save_option(cid, "Elote", 1)
    # Las categorías base obligatorias también deben quedar completas.
    required_ids = [category["options"][0]["id"] for category in pastas.list_categories(active_only=True)
                    if category["required"]]
    # El mínimo configurado de Toppings se valida independientemente del indicador required.
    with pytest.raises(ValidationError, match="Toppings"):
        pastas.validate_selection(required_ids)
    assert len(pastas.validate_selection(required_ids + [first])) == len(required_ids) + 1
    assert len(pastas.validate_selection(required_ids + [first, second])) == len(required_ids) + 2
    with pytest.raises(ValidationError, match="máximo 2"):
        pastas.validate_selection(required_ids + [first, second, third])

def test_regular_product_does_not_use_pasta_builder(pastas,catalog):
    pastas.ensure_defaults()
    pid=catalog.add_product("Hamburguesa",80)
    assert not pastas.is_pasta_product(pid)
    product=pastas.db.one("SELECT id FROM products WHERE name='Arma tu pasta'")
    assert pastas.is_pasta_product(product["id"])

def test_checkout_stores_pasta_snapshot(pastas,sales):
    pastas.ensure_defaults()
    product=pastas.db.one("SELECT id,price FROM products WHERE name='Arma tu pasta'")
    cats=pastas.list_categories(active_only=True,available_only=True)
    ids=[c["options"][0]["id"] for c in cats if c["required"]]
    ids.append(next(o["id"] for c in cats for o in c["options"] if o["name"]=="Camarón"))
    snap=pastas.validate_selection(ids); unit=product["price"]+pastas.selection_total(snap)
    sales.open_session(0)
    result=sales.checkout([{"product_id":product["id"],"name":"Arma tu pasta","unit_price":unit,
        "quantity":1,"note":"","modifiers":snap}],"mesa","efectivo")
    saved=json.loads(result["items"][0]["modifiers_json"])
    assert any(x["group"]=="Proteínas" and x["option"]=="Camarón" for x in saved)
    assert result["items"][0]["unit_price"]==pytest.approx(120)
