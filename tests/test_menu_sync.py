"""Protocolo de sincronización PC ⇄ APK (docs/PROTOCOLO_APK.md).

- `menu` / `sync` con `menu_version` (huella del menú) e `image_id`.
- Miniaturas JPEG en base64 (`image` / `images`).
- `menu_version` en `login`, `ping` y `comandas` para detectar cambios.
- Sesión revocada si el usuario fue eliminado en la PC.
- `set_status` desde la APK cocina registra al usuario de cocina.
"""
from __future__ import annotations

import base64
import json
import socket
from pathlib import Path

import pytest

from app.core.network.comanda_server import ComandaServer
from app.core.network.menu_sync import MenuSync, resolve_image
from app.core.services.catalog_service import CatalogService
from app.core.services.comanda_service import ComandaService
from app.core.services.waiter_service import WaiterService


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _rpc(port: int, payload: dict) -> dict:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(
            (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
        buffer = b""
        while b"\n" not in buffer:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buffer += chunk
    return json.loads(buffer.decode("utf-8"))


def _png(path: Path, color=(200, 30, 30), size=(800, 600)) -> Path:
    from PIL import Image

    Image.new("RGB", size, color).save(path, "PNG")
    return path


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
def sync(db, tmp_path):
    return MenuSync(db, thumbs_dir=tmp_path / "thumbs", background=False)


@pytest.fixture()
def server(comandas, catalog, bus, settings, waiters, sync):
    settings.update({"comandas.enabled": True, "comandas.port": _free_port()})
    srv = ComandaServer(comandas, catalog, bus, settings,
                        waiter_service=waiters, menu_sync=sync)
    assert srv.start() is True
    yield srv
    srv.stop()


# ----------------------------------------------------------------------
# MenuSync (sin red)
# ----------------------------------------------------------------------

class TestMenuSync:
    def test_resolve_image_formats(self, tmp_path):
        img = _png(tmp_path / "taco al pastor.png")
        assert resolve_image(str(img)) == img
        assert resolve_image(img.as_uri()) == img           # file:///…%20…
        assert resolve_image("") is None
        assert resolve_image(str(tmp_path / "no-existe.png")) is None

    def test_version_changes_with_menu(self, catalog, sync, tmp_path):
        v0 = sync.menu_version()
        cat = catalog.add_category("Tacos")
        pid = catalog.add_product("Pastor", 25, category_id=cat)
        v1 = sync.menu_version()
        assert v1 != v0
        assert sync.menu_version() == v1                    # estable
        catalog.update_product(pid, "Pastor", 28, category_id=cat)
        v2 = sync.menu_version()
        assert v2 != v1                                     # cambió precio
        img = _png(tmp_path / "pastor.png")
        catalog.update_product(pid, "Pastor", 28, category_id=cat,
                               image=img.as_uri())
        v3 = sync.menu_version()
        assert v3 != v2                                     # nueva imagen
        catalog.set_product_available(pid, False)
        menu = sync.build_menu()
        assert menu["products"] == []                       # oculto en APK
        assert menu["menu_version"] != v3

    def test_menu_fields(self, catalog, sync, tmp_path):
        cat = catalog.add_category("Bebidas")
        img = _png(tmp_path / "agua.png")
        catalog.add_product("Agua", 15, category_id=cat, image=str(img))
        catalog.add_product("Refresco", 20, category_id=cat)
        menu = sync.build_menu()
        by_name = {p["name"]: p for p in menu["products"]}
        assert by_name["Agua"]["image_available"] is True
        assert len(by_name["Agua"]["image_id"]) == 16
        assert by_name["Refresco"]["image_available"] is False
        assert by_name["Refresco"]["image_id"] == ""
        assert by_name["Agua"]["category"] == "Bebidas"
        assert by_name["Agua"]["category_id"] == cat
        assert menu["categories"] == [{"id": cat, "name": "Bebidas",
                                       "sort": 0}]

    def test_thumbnail_is_small_jpeg_and_cached(self, catalog, sync, tmp_path):
        from PIL import Image
        import io

        img = _png(tmp_path / "grande.png", size=(1600, 1200))
        pid = catalog.add_product("Grande", 10, image=str(img))
        payload = sync.image_payload(pid, 256)
        assert payload["ok"] is True and payload["mime"] == "image/jpeg"
        assert len(payload["data"]) <= 56_000
        data = base64.b64decode(payload["data"])
        with Image.open(io.BytesIO(data)) as thumb:
            assert thumb.format == "JPEG"
            assert max(thumb.size) == 256                   # ajustada
        cached = list((tmp_path / "thumbs").glob("*_256.jpg"))
        assert len(cached) == 1

    def test_image_missing(self, catalog, sync):
        pid = catalog.add_product("Sin foto", 10)
        assert sync.image_payload(pid)["ok"] is False
        assert sync.image_payload(9999)["ok"] is False


# ----------------------------------------------------------------------
# Protocolo por TCP (lo que usará la APK)
# ----------------------------------------------------------------------

class TestProtocol:
    def test_login_trae_menu_version_y_sync(self, server, catalog, waiters):
        waiters.add_waiter("Ana", "1234")
        catalog.add_product("Agua", 15)
        login = _rpc(server.port, {"action": "login", "role": "mesero",
                                   "user": "Ana", "pin": "1234"})
        assert login["ok"] is True and login["menu_version"]
        assert login["protocol"] == 2
        uid = login["user"]["id"]

        # Primera apertura: APK sin versión → menú completo
        first = _rpc(server.port, {"action": "sync", "user_id": uid})
        assert first["changed"] is True
        assert [p["name"] for p in first["products"]] == ["Agua"]
        assert first["menu_version"] == login["menu_version"]

        # Sin cambios → respuesta mínima
        same = _rpc(server.port, {"action": "sync", "user_id": uid,
                                  "menu_version": first["menu_version"]})
        assert same == {"ok": True, "changed": False,
                        "menu_version": first["menu_version"]}

        # La PC agrega un producto → la versión cambia en ping/comandas
        catalog.add_product("Taco", 25)
        ping = _rpc(server.port, {"action": "ping"})
        assert ping["menu_version"] != first["menu_version"]
        poll = _rpc(server.port, {"action": "comandas", "user_id": uid})
        assert poll["menu_version"] == ping["menu_version"]
        updated = _rpc(server.port, {"action": "sync", "user_id": uid,
                                     "menu_version": first["menu_version"]})
        assert updated["changed"] is True
        assert sorted(p["name"] for p in updated["products"]) == ["Agua", "Taco"]

    def test_menu_legacy_fields(self, server, catalog):
        catalog.add_product("Agua", 15)
        menu = _rpc(server.port, {"action": "menu"})
        product = menu["products"][0]
        for key in ("id", "name", "price", "category"):   # compatibilidad
            assert key in product
        assert "image_id" in product and "menu_version" in menu

    def test_images_batch(self, server, catalog, tmp_path):
        a = catalog.add_product("A", 1, image=str(_png(tmp_path / "a.png")))
        b = catalog.add_product("B", 1, image=str(_png(tmp_path / "b.png",
                                                       color=(0, 0, 255))))
        c = catalog.add_product("C", 1)
        single = _rpc(server.port, {"action": "image", "product_id": a,
                                    "size": 128})
        assert single["ok"] is True and single["size"] == 128
        batch = _rpc(server.port, {"action": "images",
                                   "product_ids": [a, b, c], "size": 96})
        assert sorted(i["product_id"] for i in batch["images"]) == [a, b]
        assert batch["missing"] == [c] and batch["deferred"] == []
        menu = _rpc(server.port, {"action": "menu"})
        ids = {p["id"]: p["image_id"] for p in menu["products"]}
        assert {i["product_id"]: i["image_id"] for i in batch["images"]} == \
            {a: ids[a], b: ids[b]}

    def test_sesion_revocada_al_eliminar(self, server, waiters):
        row = waiters.add_waiter("Ana", "1234")
        login = _rpc(server.port, {"action": "login", "role": "mesero",
                                   "user": "Ana", "pin": "1234"})
        uid = login["user"]["id"]
        ok = _rpc(server.port, {"action": "comandas", "user_id": uid})
        assert ok["ok"] is True
        waiters.delete_waiter(row["id"])
        revoked = _rpc(server.port, {"action": "comandas", "user_id": uid})
        assert revoked["ok"] is False and revoked["session_revoked"] is True
        sync = _rpc(server.port, {"action": "sync", "user_id": uid})
        assert sync["session_revoked"] is True
        # ping/login siguen disponibles para volver a entrar
        assert _rpc(server.port, {"action": "ping", "user_id": uid})["ok"]

    def test_cocina_set_status_registra_pero_no_es_propietaria(
            self, server, waiters, comandas):
        chef = waiters.add_waiter("Chef Beto", "4321", role="cocina")
        login = _rpc(server.port, {"action": "login", "role": "cocina",
                                   "user": "Chef Beto", "pin": "4321"})
        uid = login["user"]["id"]
        created = comandas.create_comanda(items=[{"name": "Taco", "qty": 1}])
        r = _rpc(server.port, {"action": "set_status", "role": "cocina",
                               "user_id": uid, "id": created["id"],
                               "status": "en_preparacion"})
        assert r["ok"] is True
        stored = comandas.get_comanda(created["id"])
        assert stored["kitchen_id"] == chef["id"]
        assert stored["kitchen_user"] == "Chef Beto"
        # Atenderla NO la hace suya: eliminar al chef conserva la comanda
        assert waiters.delete_waiter(chef["id"])["history_deleted"] == 0
        assert [c["id"] for c in comandas.list_comandas()] == [created["id"]]
