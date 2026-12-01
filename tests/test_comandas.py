"""Pruebas de comandas de meseros: servicio, servidor LAN y tipos de insumo."""
from __future__ import annotations

import json
import socket

import pytest

from app.core.network.comanda_server import ComandaServer, lan_ip
from app.core.services.catalog_service import CatalogService
from app.core.services.comanda_service import ComandaError, ComandaService


@pytest.fixture()
def comandas(db, bus):
    return ComandaService(db, bus)


@pytest.fixture()
def catalog_svc(db, bus):
    return CatalogService(db, bus)


class TestComandaService:
    def test_create_and_get(self, comandas):
        created = comandas.create_comanda(
            [{"product_id": 1, "name": "Tacos", "qty": 2, "note": "sin cebolla"}],
            waiter="Juan", table_name="Mesa 5", device="192.168.1.50")
        assert created["folio"] == 1
        assert created["status"] == "pendiente"
        assert created["waiter"] == "Juan"
        assert created["table_name"] == "Mesa 5"
        assert created["items"][0]["note"] == "sin cebolla"

    def test_folio_increments(self, comandas):
        comandas.create_comanda([{"name": "A", "qty": 1}])
        second = comandas.create_comanda([{"name": "B", "qty": 1}])
        assert second["folio"] == 2

    def test_rejects_empty_items(self, comandas):
        with pytest.raises(ComandaError):
            comandas.create_comanda([])
        with pytest.raises(ComandaError):
            comandas.create_comanda([{"name": "", "qty": 1}])

    def test_defaults_qty(self, comandas):
        created = comandas.create_comanda([{"name": "X", "qty": "abc"}])
        assert created["items"][0]["qty"] == 1.0

    def test_status_flow(self, comandas):
        created = comandas.create_comanda([{"name": "A", "qty": 1}])
        comanda_id = created["id"]
        for status in ("en_preparacion", "lista", "entregada"):
            updated = comandas.set_status(comanda_id, status)
            assert updated["status"] == status
        with pytest.raises(ComandaError):
            comandas.set_status(comanda_id, "vacio")

    def test_list_by_status_and_counts(self, comandas):
        first = comandas.create_comanda([{"name": "A", "qty": 1}])
        comandas.create_comanda([{"name": "B", "qty": 1}])
        comandas.set_status(first["id"], "lista")
        pendientes = comandas.list_comandas(status="pendiente")
        assert len(pendientes) == 1
        assert pendientes[0]["folio"] == 2
        counts = comandas.counts_by_status()
        assert counts["pendiente"] == 1
        assert counts["lista"] == 1
        assert counts["entregada"] == 0

    def test_get_missing(self, comandas):
        with pytest.raises(ComandaError):
            comandas.get_comanda(999)


class TestComandaServer:
    @staticmethod
    def _free_port() -> int:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        return port

    @staticmethod
    def _rpc(host: str, port: int, payload: dict) -> dict:
        with socket.create_connection((host, port), timeout=8) as sock:
            sock.sendall(
                (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            buffer = b""
            while b"\n" not in buffer:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                buffer += chunk
        return json.loads(buffer.decode("utf-8"))

    @pytest.fixture()
    def server(self, comandas, catalog_svc, bus, settings):
        server = ComandaServer(comandas, catalog_svc, bus, settings)
        yield server
        server.stop()

    def test_roundtrip_ping_menu_comanda(self, server, settings, comandas):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port()})
        assert server.start() is True
        port = server.port

        ping = self._rpc("127.0.0.1", port, {"action": "ping"})
        assert ping["ok"] is True

        menu = self._rpc("127.0.0.1", port, {"action": "menu"})
        assert menu["ok"] is True and "products" in menu

        response = self._rpc("127.0.0.1", port, {
            "action": "new_comanda",
            "waiter": "Ana", "table": "Mesa 2",
            "items": [{"name": "Agua", "qty": 2, "note": "sin hielo"}],
        })
        assert response["ok"] is True
        assert response["folio"] == 1
        rows = comandas.list_comandas(status="pendiente")
        assert rows and rows[0]["waiter"] == "Ana"
        assert rows[0]["device"] == "127.0.0.1"

    def test_token_required(self, server, settings):
        settings.update({"comandas.enabled": True,
                         "comandas.port": self._free_port(),
                         "comandas.token": "1234"})
        assert server.start() is True
        port = server.port

        bad = self._rpc("127.0.0.1", port, {"action": "ping"})
        assert bad["ok"] is False
        good = self._rpc("127.0.0.1", port, {"action": "ping", "token": "1234"})
        assert good["ok"] is True

    def test_disabled_does_not_start(self, server, settings):
        settings.update({"comandas.enabled": False})
        assert server.start() is False
        assert server.is_running() is False

    def test_handle_unknown_action(self, comandas, catalog_svc, bus, settings):
        server = ComandaServer(comandas, catalog_svc, bus, settings)
        response = server.handle({"action": "nada"})
        assert response["ok"] is False

    def test_register_device_roles(self, comandas, catalog_svc, bus, settings):
        server = ComandaServer(comandas, catalog_svc, bus, settings)
        ok = server.handle({"action": "register_device", "role": "mesero",
                            "device_name": "Moto 1"}, source="192.168.1.30")
        assert ok["ok"] is True
        bad = server.handle({"action": "register_device", "role": "x"},
                            source="192.168.1.31")
        assert bad["ok"] is False
        devices = server.devices()
        assert any(d["name"] == "Moto 1" and d["role"] == "mesero"
                   for d in devices)

    def test_tables_over_network(self, comandas, catalog_svc, bus, settings):
        server = ComandaServer(comandas, catalog_svc, bus, settings)
        added = server.handle({"action": "add_table", "name": "Terraza 1",
                               "seats": 6})
        assert added["ok"] is True and added["table"]["seats"] == 6
        tables = server.handle({"action": "tables"})
        assert tables["ok"] is True
        assert any(t["name"] == "Terraza 1" for t in tables["tables"])

    def test_lan_ip_returns_string(self):
        # IP real de la PC o «» (sin red local); NUNCA 127.0.0.1
        from app.core.network.comanda_server import is_lan_candidate

        ip = lan_ip()
        assert isinstance(ip, str) and (ip == "" or is_lan_candidate(ip))


class TestIngredientTypes:
    def test_add_list_update_and_filter(self, db, bus, settings):
        from app.core.services.inventory_service import InventoryService

        svc = InventoryService(db, bus, settings)
        ing_id = svc.add_ingredient(
            "Harina de trigo", "kg", itype="Harinas")
        svc.add_ingredient("Refresco", "L", itype="Bebidas")
        types = svc.ingredient_types()
        assert types == ["Bebidas", "Harinas"]

        only = svc.list_ingredients(itype="Harinas")
        assert [r["name"] for r in only] == ["Harina de trigo"]

        svc.update_ingredient(
            ing_id, "Harina de maíz", "kg", min_stock=2, cost=10,
            itype="Harinas")
        rows = svc.list_ingredients(search="maíz")
        assert rows[0]["itype"] == "Harinas"
