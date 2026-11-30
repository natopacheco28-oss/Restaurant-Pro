"""Integración con la APK «Restaurant Pro Móvil 1.1» por el servidor TCP.

Cubre: reset_user_data, user_status, fotos (menu.image_available +
product_image), foto completa de cocina (since_id=0), límite de 64 KiB por
respuesta y compatibilidad con las acciones existentes.
"""
from __future__ import annotations

import base64
import io
import json
import os
import socket

import pytest

from app.core.network import menu_sync as menu_sync_module
from app.core.network.comanda_server import ComandaServer
from app.core.network.menu_sync import MenuSync
from app.core.services.catalog_service import CatalogService
from app.core.services.comanda_service import ComandaService
from app.core.services.customer_service import CustomerService
from app.core.services.waiter_service import WaiterService

LIMIT = 64 * 1024
DEV_PIN = "1208"


# ----------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------

def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _raw(port: int, payload: dict) -> bytes:
    """Como la APK: una conexión, una línea JSON → una línea JSON."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        sock.sendall((json.dumps(payload, ensure_ascii=False) + "\n")
                     .encode("utf-8"))
        buffer = b""
        while b"\n" not in buffer:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buffer += chunk
    return buffer


def _rpc(port: int, payload: dict) -> dict:
    line = _raw(port, payload)
    assert line.endswith(b"\n") and line.count(b"\n") == 1
    assert len(line) <= LIMIT, f"respuesta de {len(line)} bytes > 64 KiB"
    return json.loads(line.decode("utf-8"))


def _image(path, size=(800, 600), color=(200, 40, 40), noise=False, fmt=None):
    from PIL import Image

    if noise:
        img = Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))
    else:
        img = Image.new("RGB", size, color)
    img.save(path, fmt or path.suffix.lstrip(".").upper().replace("JPG", "JPEG"))
    return path


# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------

@pytest.fixture()
def catalog(db, bus):
    return CatalogService(db, bus)


@pytest.fixture()
def waiters(db, bus):
    return WaiterService(db, bus)


@pytest.fixture()
def comandas(db, bus):
    return ComandaService(db, bus)


@pytest.fixture()
def customers(db, bus, settings):
    return CustomerService(db, bus, settings)


@pytest.fixture()
def sync(db, tmp_path):
    return MenuSync(db, thumbs_dir=tmp_path / "thumbs", background=False)


@pytest.fixture()
def server(comandas, catalog, bus, settings, waiters, customers, sync):
    settings.update({"comandas.enabled": True, "comandas.port": _free_port()})
    srv = ComandaServer(comandas, catalog, bus, settings,
                        customer_service=customers, waiter_service=waiters,
                        menu_sync=sync)
    assert srv.start() is True
    yield srv
    srv.stop()


@pytest.fixture()
def staff(server, waiters):
    """Ana (mesero), Beto (mesero) y Chef (cocina) con sesión iniciada."""
    ana = waiters.add_waiter("Ana López", "1111")
    beto = waiters.add_waiter("Beto Ruiz", "2222")
    chef = waiters.add_waiter("Chef Lola", "3333", role="cocina")
    return {"ana": ana, "beto": beto, "chef": chef}


def _comanda(port, user, role, item="Taco", table="Mesa 1", **extra):
    body = {"action": "new_comanda", "user_id": user["id"], "role": role,
            "waiter_id": user["id"] if role == "mesero" else 0,
            "table": table, "items": [{"name": item, "qty": 1}]}
    body.update(extra)
    response = _rpc(port, body)
    assert response["ok"] is True, response
    return response


def _reset(port, user_id, role, pin=DEV_PIN, **extra):
    body = {"action": "reset_user_data", "user_id": user_id, "role": role,
            "developer_pin": pin}
    body.update(extra)
    return _rpc(port, body)


# ----------------------------------------------------------------------
# 1. reset_user_data
# ----------------------------------------------------------------------

class TestResetUserData:
    def test_reset_mesero(self, server, staff, comandas, db):
        port, ana, beto = server.port, staff["ana"], staff["beto"]
        a1 = _comanda(port, ana, "mesero", "Agua")
        _comanda(port, ana, "mesero", "Taco")
        b1 = _comanda(port, beto, "mesero", "Sopa")
        # Datos compartidos / de propietario incierto
        pc = comandas.create_comanda(items=[{"name": "Café", "qty": 1}],
                                     waiter="Ana López",
                                     waiter_id=ana["id"], device="PC")
        legacy = comandas.create_comanda(items=[{"name": "Pan", "qty": 1}],
                                         waiter="Ana López")
        assert comandas.get_comanda(a1["id"])["created_by_id"] == ana["id"]

        response = _reset(port, ana["id"], "mesero")
        assert response == {"ok": True, "deleted": True, "user_id": ana["id"],
                            "role": "mesero", "deleted_count": 2,
                            "message": "Datos eliminados correctamente."}
        left = sorted(c["id"] for c in comandas.list_comandas())
        assert left == sorted([b1["id"], pc["id"], legacy["id"]])
        # La cuenta permanece y puede volver a entrar
        login = _rpc(port, {"action": "login", "role": "mesero",
                            "user": "Ana López", "pin": "1111"})
        assert login["ok"] is True and login["user"]["id"] == ana["id"]
        status = _rpc(port, {"action": "user_status", "user_id": ana["id"],
                             "role": "mesero"})
        assert status["registered"] is True

    def test_reset_cocina(self, server, staff, comandas):
        port, chef, ana = server.port, staff["chef"], staff["ana"]
        own = _comanda(port, chef, "cocina", "Pedido de cocina")
        waiter_c = _comanda(port, ana, "mesero", "Taco")
        # Cocina AVANZA la comanda de Ana: no la hace suya
        r = _rpc(port, {"action": "set_status", "id": waiter_c["id"],
                        "status": "lista", "role": "cocina",
                        "user_id": chef["id"]})
        assert r["ok"] is True
        response = _reset(port, chef["id"], "cocina")
        assert response["ok"] is True and response["deleted"] is True
        assert response["user_id"] == chef["id"]
        assert response["role"] == "cocina"
        assert response["deleted_count"] == 1
        ids = [c["id"] for c in comandas.list_comandas()]
        assert ids == [waiter_c["id"]]
        assert own["id"] not in ids

    def test_reintento_es_seguro(self, server, staff, comandas):
        port, ana, beto = server.port, staff["ana"], staff["beto"]
        _comanda(port, ana, "mesero")
        b1 = _comanda(port, beto, "mesero")
        first = _reset(port, ana["id"], "mesero")
        second = _reset(port, ana["id"], "mesero")     # respuesta «perdida»
        assert first["deleted"] is True and second["deleted"] is True
        assert second["deleted_count"] == 0
        assert second["user_id"] == ana["id"] and second["role"] == "mesero"
        assert [c["id"] for c in comandas.list_comandas()] == [b1["id"]]

    def test_no_toca_datos_compartidos(self, server, staff, comandas,
                                       customers, catalog, db):
        port, ana = server.port, staff["ana"]
        catalog.add_product("Agua", 15)
        table = _rpc(port, {"action": "add_table", "name": "Terraza",
                            "user_id": ana["id"], "role": "mesero"})
        assert table["ok"] is True
        _comanda(port, ana, "mesero",
                 customer={"name": "Juan Pérez", "phone": "9841234567"})
        before = {t: db.one(f"SELECT COUNT(*) n FROM {t}")["n"]
                  for t in ("dining_tables", "customers", "products",
                            "waiters")}
        assert _reset(port, ana["id"], "mesero")["ok"] is True
        after = {t: db.one(f"SELECT COUNT(*) n FROM {t}")["n"]
                 for t in before}
        assert after == before                     # mesas, clientes, menú…
        assert comandas.list_comandas() == []

    @pytest.mark.parametrize("body,fragment", [
        ({"user_id": 0, "role": "mesero"}, "modo libre"),
        ({"user_id": "x", "role": "mesero"}, "user_id inválido"),
        ({"user_id": -3, "role": "mesero"}, "user_id inválido"),
        ({"user_id": 999, "role": "mesero"}, "no registrado"),
        ({"user_id": None, "role": "admin"}, "user_id inválido"),
    ])
    def test_errores_de_validacion(self, server, staff, body, fragment):
        payload = {"action": "reset_user_data", "developer_pin": DEV_PIN}
        payload.update(body)
        response = _rpc(server.port, payload)
        assert response["ok"] is False and "deleted" not in response
        assert fragment in response["message"]

    def test_rol_incorrecto(self, server, staff, comandas):
        ana = staff["ana"]
        _comanda(server.port, ana, "mesero")
        response = _reset(server.port, ana["id"], "cocina")
        assert response["ok"] is False and "rol" in response["message"]
        assert len(comandas.list_comandas()) == 1
        bad_role = _reset(server.port, ana["id"], "admin")
        assert bad_role["ok"] is False

    def test_pin_incorrecto_y_bloqueo(self, server, staff, comandas):
        ana = staff["ana"]
        _comanda(server.port, ana, "mesero")
        for _ in range(5):
            r = _reset(server.port, ana["id"], "mesero", pin="0000")
            assert r == {"ok": False,
                         "message": "PIN de desarrollador incorrecto."}
        locked = _reset(server.port, ana["id"], "mesero")   # PIN correcto
        assert locked["ok"] is False and "Espera" in locked["message"]
        missing = _rpc(server.port, {"action": "reset_user_data",
                                     "user_id": ana["id"], "role": "mesero"})
        assert missing["ok"] is False
        assert len(comandas.list_comandas()) == 1

    def test_token_de_conexion_independiente(self, server, staff, settings):
        settings.update({"comandas.token": "9999"})
        ana = staff["ana"]
        no_token = _reset(server.port, ana["id"], "mesero")
        assert no_token == {"ok": False, "message": "PIN incorrecto."}
        ok = _reset(server.port, ana["id"], "mesero", token="9999")
        assert ok["ok"] is True and ok["deleted"] is True


# ----------------------------------------------------------------------
# 2. user_status y eliminación desde la PC
# ----------------------------------------------------------------------

class TestUserStatus:
    def test_registrado_y_luego_eliminado(self, server, staff, waiters):
        ana = staff["ana"]
        q = {"action": "user_status", "user_id": ana["id"], "role": "mesero"}
        assert _rpc(server.port, q) == {"ok": True, "user_id": ana["id"],
                                        "role": "mesero", "registered": True,
                                        "active": True}
        waiters.delete_waiter(ana["id"])
        gone = _rpc(server.port, q)
        assert gone["ok"] is True and gone["registered"] is False
        assert gone["user_id"] == ana["id"] and gone["role"] == "mesero"

    def test_rol_distinto_no_esta_registrado(self, server, staff):
        chef = staff["chef"]
        r = _rpc(server.port, {"action": "user_status",
                               "user_id": chef["id"], "role": "mesero"})
        assert r["registered"] is False and r["role"] == "mesero"

    def test_inactivo_sigue_registrado(self, server, staff, waiters):
        ana = staff["ana"]
        waiters.set_waiter(ana["id"], active=False)
        r = _rpc(server.port, {"action": "user_status", "user_id": ana["id"],
                               "role": "mesero"})
        assert r["registered"] is True and r["active"] is False

    def test_entrada_invalida_no_es_registered_false(self, server, staff):
        for body in ({"user_id": "x", "role": "mesero"},
                     {"user_id": 1, "role": "admin"}, {}):
            r = _rpc(server.port, {"action": "user_status", **body})
            assert r["ok"] is False and "registered" not in r

    def test_usuario_modo_libre(self, server, waiters):
        q = {"action": "user_status", "user_id": 0, "role": "mesero"}
        assert _rpc(server.port, q)["registered"] is True   # sin personal
        waiters.add_waiter("Ana López")
        assert _rpc(server.port, q)["registered"] is False  # ya hay personal

    def test_eliminar_en_pc_solo_borra_lo_propio(self, server, staff,
                                                 waiters, comandas):
        port, ana, beto, chef = (server.port, staff["ana"], staff["beto"],
                                 staff["chef"])
        _comanda(port, ana, "mesero", "Agua")
        b1 = _comanda(port, beto, "mesero", "Sopa")
        _rpc(port, {"action": "set_status", "id": b1["id"],
                    "status": "en_preparacion", "role": "cocina",
                    "user_id": chef["id"]})
        pc = comandas.create_comanda(items=[{"name": "Café", "qty": 1}],
                                     waiter_id=ana["id"], device="PC")
        assert waiters.delete_waiter(ana["id"])["history_deleted"] == 1
        assert waiters.delete_waiter(chef["id"])["history_deleted"] == 0
        assert sorted(c["id"] for c in comandas.list_comandas()) == \
            sorted([b1["id"], pc["id"]])

    def test_sesion_de_usuario_eliminado(self, server, staff, waiters):
        """Las acciones con user_id de un usuario eliminado no se ejecutan;
        user_status sí responde (registered:false)."""
        ana = staff["ana"]
        waiters.delete_waiter(ana["id"])
        r = _rpc(server.port, {"action": "comandas", "user_id": ana["id"]})
        assert r["ok"] is False and r.get("session_revoked") is True
        s = _rpc(server.port, {"action": "user_status", "user_id": ana["id"],
                               "role": "mesero"})
        assert s["ok"] is True and s["registered"] is False


# ----------------------------------------------------------------------
# 3. Fotos de productos
# ----------------------------------------------------------------------

class TestProductImages:
    def test_con_foto_sin_foto(self, server, catalog, tmp_path):
        with_photo = catalog.add_product(
            "Tacos", 95, image=str(_image(tmp_path / "tacos.png")))
        no_photo = catalog.add_product("Agua", 15)
        menu = _rpc(server.port, {"action": "menu"})
        by_id = {p["id"]: p for p in menu["products"]}
        assert by_id[with_photo]["image_available"] is True
        assert by_id[no_photo]["image_available"] is False
        for key in ("id", "name", "price", "category"):   # campos actuales
            assert key in by_id[no_photo]

        r = _rpc(server.port, {"action": "product_image",
                               "product_id": with_photo})
        assert set(r) == {"ok", "product_id", "image_base64"}
        assert r["ok"] is True and r["product_id"] == with_photo
        data = r["image_base64"]
        assert len(data) <= 56_000 and "\n" not in data
        assert not data.startswith("data:")
        from PIL import Image

        with Image.open(io.BytesIO(base64.b64decode(data, validate=True))) \
                as thumb:
            assert thumb.format == "JPEG" and max(thumb.size) <= 512

        none = _rpc(server.port, {"action": "product_image",
                                  "product_id": no_photo})
        assert none == {"ok": False, "message": "Imagen no disponible."}
        for bad in (99999, 0, "x", None):
            assert _rpc(server.port, {"action": "product_image",
                                      "product_id": bad})["ok"] is False

    def test_foto_enorme_se_ajusta(self, server, catalog, tmp_path):
        """Foto muy grande con ruido (no comprime bien): la miniatura baja
        de tamaño/calidad hasta caber en 56 000 caracteres."""
        big = _image(tmp_path / "enorme.jpg", size=(3000, 2400), noise=True)
        pid = catalog.add_product("Enorme", 10, image=big.as_uri())
        r = _rpc(server.port, {"action": "product_image", "product_id": pid})
        assert r["ok"] is True and len(r["image_base64"]) <= 56_000
        from PIL import Image

        raw = base64.b64decode(r["image_base64"])
        with Image.open(io.BytesIO(raw)) as thumb:
            assert max(thumb.size) <= 512

    def test_foto_fuera_de_limites_o_corrupta(self, server, catalog, tmp_path,
                                              monkeypatch):
        monkeypatch.setattr(menu_sync_module, "MAX_SOURCE_PIXELS", 1_000_000)
        huge = catalog.add_product("Gigante", 10, image=str(
            _image(tmp_path / "gigante.png", size=(1500, 1000))))
        broken_file = tmp_path / "rota.jpg"
        broken_file.write_bytes(b"no soy una imagen")
        broken = catalog.add_product("Rota", 10, image=str(broken_file))
        menu = _rpc(server.port, {"action": "menu"})
        by_id = {p["id"]: p for p in menu["products"]}
        assert by_id[huge]["image_available"] is False
        assert by_id[broken]["image_available"] is False
        for pid in (huge, broken):
            assert _rpc(server.port, {"action": "product_image",
                                      "product_id": pid}) == \
                {"ok": False, "message": "Imagen no disponible."}

    def test_formatos_png_webp_jpeg(self, server, catalog, tmp_path):
        for name in ("a.png", "b.webp", "c.jpg"):
            pid = catalog.add_product(name, 1, image=str(
                _image(tmp_path / name, size=(1024, 768))))
            r = _rpc(server.port, {"action": "product_image",
                                   "product_id": pid})
            assert r["ok"] is True, name

    def test_store_product_image_copia_portable(self, tmp_path):
        from app.core.network.menu_sync import resolve_image, store_product_image

        src = _image(tmp_path / "foto original.png")
        dest = tmp_path / "imgs" / "productos"
        stored = store_product_image(src.as_uri(), dest_dir=dest)
        path = resolve_image(stored)
        assert path is not None and path.parent == dest
        assert store_product_image(stored, dest_dir=dest) == stored  # idem
        assert store_product_image("", dest_dir=dest) == ""
        bad = tmp_path / "x.png"
        bad.write_bytes(b"basura")
        with pytest.raises(ValueError):
            store_product_image(str(bad), dest_dir=dest)

    def test_menu_grande_cabe_en_64k(self, server, catalog, tmp_path):
        for i in range(400):
            catalog.add_product(f"Platillo especial de la casa número {i:03d}",
                                100 + i)
        menu = _rpc(server.port, {"action": "menu"})   # _rpc valida 64 KiB
        assert menu["ok"] is True and len(menu["products"]) == 400
        assert all("image_available" in p for p in menu["products"])


# ----------------------------------------------------------------------
# 4. Sincronización de cocina
# ----------------------------------------------------------------------

class TestKitchenSnapshot:
    def test_since_id_0_devuelve_todas_las_activas(self, server, comandas):
        created = [comandas.create_comanda(
            items=[{"name": f"Plato {i}", "qty": 1}]) for i in range(120)]
        comandas.set_status(created[0]["id"], "entregada")
        comandas.set_status(created[1]["id"], "cancelada")
        comandas.set_status(created[2]["id"], "lista")
        full = _rpc(server.port, {"action": "comandas",
                                  "exclude_delivered": True, "since_id": 0})
        ids = [c["id"] for c in full["comandas"]]
        assert len(ids) == 118 and full["full"] is True and full["count"] == 118
        assert created[0]["id"] not in ids and created[1]["id"] not in ids
        by_id = {c["id"]: c for c in full["comandas"]}
        assert by_id[created[2]["id"]]["status"] == "lista"
        # Borrada en la PC → desaparece de la foto completa
        comandas.db.execute("DELETE FROM comandas WHERE id = ?",
                            (created[5]["id"],))
        again = _rpc(server.port, {"action": "comandas",
                                   "exclude_delivered": True, "since_id": 0})
        assert created[5]["id"] not in [c["id"] for c in again["comandas"]]

    def test_incremental_conserva_comportamiento(self, server, comandas):
        created = [comandas.create_comanda(
            items=[{"name": f"Plato {i}", "qty": 1}]) for i in range(100)]
        inc = _rpc(server.port, {"action": "comandas",
                                 "exclude_delivered": True,
                                 "since_id": created[9]["id"]})
        ids = [c["id"] for c in inc["comandas"]]
        assert ids[0] == created[10]["id"] and len(ids) == 80
        assert "full" not in inc
        legacy = _rpc(server.port, {"action": "comandas"})
        assert len(legacy["comandas"]) == 80              # sin cambios

    def test_foto_completa_dentro_de_64k(self, server, comandas):
        from app.core.network.comanda_server import response_size

        note = "Sin cebolla, salsa aparte, tortillas de maíz bien doradas."
        for i in range(110):
            comandas.create_comanda(
                items=[{"name": f"Platillo {j}", "qty": 2} for j in range(2)],
                table_name=f"Mesa {i}", note=note)
        raw = comandas.list_comandas(limit=5000, exclude_delivered=True)
        assert response_size({"ok": True, "comandas": raw}) > LIMIT
        full = _rpc(server.port, {"action": "comandas",
                                  "exclude_delivered": True, "since_id": 0})
        assert full["ok"] is True and len(full["comandas"]) == 110
        assert full.get("compact") is True
        first = full["comandas"][0]
        for key in ("id", "folio", "status", "items", "table_name", "waiter"):
            assert key in first

    def test_demasiadas_no_se_recortan_en_silencio(self, server, comandas):
        note = "x" * 400
        for i in range(200):
            comandas.create_comanda(
                items=[{"name": "Plato", "qty": 1, "note": note}], note=note)
        r = _rpc(server.port, {"action": "comandas",
                               "exclude_delivered": True, "since_id": 0})
        assert r["ok"] is False and "64 KiB" in r["message"]


# ----------------------------------------------------------------------
# 5. Compatibilidad de las acciones existentes
# ----------------------------------------------------------------------

class TestCompatibility:
    def test_acciones_existentes(self, server, staff, catalog, comandas):
        port, ana = server.port, staff["ana"]
        catalog.add_product("Agua", 15)
        assert _rpc(port, {"action": "ping"})["ok"] is True
        w = _rpc(port, {"action": "waiters", "role": "mesero"})
        assert {x["name"] for x in w["waiters"]} == {"Ana López", "Beto Ruiz"}
        login = _rpc(port, {"action": "login", "role": "mesero",
                            "user": "Ana López", "pin": "1111"})
        assert login["ok"] is True
        menu = _rpc(port, {"action": "menu"})
        assert menu["products"][0]["name"] == "Agua"
        assert _rpc(port, {"action": "categories"})["ok"] is True
        # Comanda «a la antigua»: nombre + PIN, sin user_id
        legacy = _rpc(port, {"action": "new_comanda", "waiter": "Ana López",
                             "pin": "1111", "table": "Mesa 2",
                             "items": [{"name": "Agua", "qty": 1}]})
        assert legacy["ok"] is True
        stored = comandas.get_comanda(legacy["id"])
        assert stored["waiter_id"] == ana["id"]
        assert stored["created_by_id"] == ana["id"]       # identificada
        free = _rpc(port, {"action": "new_comanda", "waiter": "Alguien",
                           "items": [{"name": "Agua", "qty": 1}]})
        assert free["ok"] is True
        # Nombra a otra persona: propietario no inequívoco → sin dueño
        assert comandas.get_comanda(free["id"])["created_by_id"] == 0
        # Sin mesero en la comanda, desde el dispositivo con sesión de Ana
        mine = _rpc(port, {"action": "new_comanda",
                           "items": [{"name": "Agua", "qty": 1}]})
        assert comandas.get_comanda(mine["id"])["created_by_id"] == ana["id"]
        st = _rpc(port, {"action": "set_status", "id": legacy["id"],
                         "status": "lista"})
        assert st["ok"] is True and st["status"] == "lista"
        assert _rpc(port, {"action": "tables"})["ok"] is True
        assert _rpc(port, {"action": "customers"})["ok"] is True
        unknown = _rpc(port, {"action": "no_existe"})
        assert unknown["ok"] is False

    def test_pc_sin_sesion_no_tiene_propietario(self, server, comandas):
        r = _rpc(server.port, {"action": "new_comanda", "waiter": "Libre",
                               "items": [{"name": "Agua", "qty": 1}]})
        assert comandas.get_comanda(r["id"])["created_by_id"] == 0
