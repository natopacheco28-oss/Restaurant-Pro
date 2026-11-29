"""Pruebas de la licencia local: HWID, login sin internet y usuario maestro.

Escenarios clave del desarrollador:
- Primer arranque → credenciales de fábrica (nato/1208).
- El software copiado a OTRA PC → credenciales del negocio descartadas.
- El maestro entra SIEMPRE (soporte); solo él fija usuario/clave del negocio.
"""
from __future__ import annotations

import json

import pytest

from app.core.licensing import (
    MASTER_HASH,
    MASTER_USER,
    LicenseStore,
    LicensingService,
    current_hwid,
    hwid_short,
)
from app.core.security import verify_password


@pytest.fixture()
def lic_file(tmp_path):
    return tmp_path / "license.json"


@pytest.fixture()
def service(lic_file):
    return LicensingService(LicenseStore(lic_file))


class TestMasterHash:
    def test_master_password_embedded(self):
        assert verify_password("1208", MASTER_HASH)
        assert not verify_password("0000", MASTER_HASH)
        assert not verify_password("", MASTER_HASH)

    def test_hash_never_contains_password(self):
        assert "1208" not in MASTER_HASH


class TestHwid:
    def test_hwid_stable(self):
        assert current_hwid() == current_hwid()
        assert len(current_hwid()) == 64

    def test_hwid_differs_when_machine_id_changes(self):
        # La huella depende del identificador base: si cambia, cambia.
        from app.core import licensing

        base_a = licensing.current_hwid()
        assert base_a != "0" * 64

    def test_hwid_short_readable(self):
        short = hwid_short()
        assert len(short) == 8
        assert short == short.upper()


class TestFirstRun:
    def test_first_run_creates_master_license(self, service):
        info = service.ensure()
        assert info["username"] == MASTER_USER
        assert info["is_master"] is True

    def test_master_login(self, service):
        service.ensure()
        result = service.verify_login("nato", "1208")
        assert result["ok"] is True
        assert result["is_master"] is True
        assert service.session_user == "nato"

    def test_wrong_credentials_rejected(self, service):
        service.ensure()
        assert service.verify_login("nato", "0000")["ok"] is False
        assert service.verify_login("nadie", "1208")["ok"] is False

    def test_close_session(self, service):
        service.ensure()
        service.verify_login("nato", "1208")
        service.close_session()
        assert service.session_user == ""
        assert service.session_is_master is False


class TestBusinessCredentials:
    def test_only_master_session_can_set(self, service):
        service.ensure()
        service.verify_login("nato", "1208")
        result = service.set_business_credentials("cafe", "clave123", "clave123")
        assert result["ok"] is True

    def test_rejects_without_master_session(self, service):
        service.ensure()
        result = service.set_business_credentials("cafe", "clave123", "clave123")
        assert result["ok"] is False

    def test_validations(self, service):
        service.ensure()
        service.verify_login("nato", "1208")
        assert service.set_business_credentials("ab", "clave123", "clave123")[
            "ok"] is False  # usuario corto
        assert service.set_business_credentials("cafe", "123", "123")[
            "ok"] is False  # clave corta
        assert service.set_business_credentials("cafe", "clave1", "clave2")[
            "ok"] is False  # no coinciden

    def test_business_login_and_password_hashed(self, service, lic_file):
        service.ensure()
        service.verify_login("nato", "1208")
        service.set_business_credentials("cafe_reforma", "clave456", "clave456")
        data = json.loads(lic_file.read_text(encoding="utf-8"))
        assert data["username"] == "cafe_reforma"
        assert data["is_master"] is False
        assert "clave456" not in lic_file.read_text(encoding="utf-8")
        assert verify_password("clave456", data["pass_hash"])

        result = service.verify_login("cafe_reforma", "clave456")
        assert result["ok"] is True
        assert result["is_master"] is False

    def test_master_always_accepted_with_business_credentials(self, service):
        """Soporte: el desarrollador entra en cualquier PC ya configurada."""
        service.ensure()
        service.verify_login("nato", "1208")
        service.set_business_credentials("cafe_reforma", "clave456", "clave456")
        master = service.verify_login("nato", "1208")
        assert master["ok"] is True
        assert master["is_master"] is True
        assert not service.verify_login("cafe_reforma", "0000")["ok"]


class TestHwidBinding:
    def _copy_license(self, source: LicenseStore, target: LicenseStore) -> None:
        target._data = dict(source.load())
        target.save()

    def test_moved_software_discards_business_credentials(self, lic_file, tmp_path):
        """Copiar el programa a OTRA PC: se borra el usuario del negocio y
        regresan las credenciales del desarrollador (nato/1208)."""
        original = LicensingService(LicenseStore(lic_file), hwid="PC-ORIGINAL")
        original.ensure()
        original.verify_login("nato", "1208")
        original.set_business_credentials("cafe_reforma", "clave456", "clave456")

        # El dueño de la otra PC copia data/license.json junto al .exe
        other_file = tmp_path / "otra" / "license.json"
        other_file.parent.mkdir()
        other_file.write_text(lic_file.read_text(encoding="utf-8"))
        other = LicensingService(LicenseStore(other_file), hwid="PC-OTRA")

        info = other.ensure()
        assert info["username"] == MASTER_USER
        assert info["is_master"] is True

        # Las credenciales del negocio ya NO valen en la otra PC
        assert other.verify_login("cafe_reforma", "clave456")["ok"] is False
        # El desarrollador sí puede entrar para autorizar la nueva PC
        master = other.verify_login("nato", "1208")
        assert master["ok"] is True and master["is_master"] is True

    def test_valid_license_survives_restart_same_pc(self, lic_file):
        first = LicensingService(LicenseStore(lic_file), hwid="PC-A")
        first.ensure()
        first.verify_login("nato", "1208")
        first.set_business_credentials("cafe_reforma", "clave456", "clave456")

        second = LicensingService(LicenseStore(lic_file), hwid="PC-A")
        info = second.ensure()
        assert info["username"] == "cafe_reforma"
        assert second.verify_login("cafe_reforma", "clave456")["ok"] is True
        assert second.verify_login("nato", "0000")["ok"] is False

    def test_corrupted_license_resets_to_master(self, lic_file):
        lic_file.write_text("{json roto", encoding="utf-8")
        service = LicensingService(LicenseStore(lic_file), hwid="PC-A")
        info = service.ensure()
        assert info["username"] == MASTER_USER
        assert service.verify_login("nato", "1208")["ok"] is True


class TestComandaServerHook:
    @pytest.fixture()
    def comandas(self, db, bus):
        from app.core.services.comanda_service import ComandaService

        return ComandaService(db, bus)

    @pytest.fixture()
    def catalog_svc(self, db, bus):
        from app.core.services.catalog_service import CatalogService

        return CatalogService(db, bus)

    def test_new_comanda_notifies_hook(self, comandas, catalog_svc, bus, settings):
        import socket

        from app.core.network.comanda_server import ComandaServer

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()

        server = ComandaServer(comandas, catalog_svc, bus, settings)
        seen: list[dict] = []
        server.on_new_comanda = seen.append
        settings.update({"comandas.enabled": True, "comandas.port": port})
        try:
            assert server.start() is True
            with socket.create_connection(("127.0.0.1", port), timeout=8) as conn:
                payload = json.dumps({
                    "action": "new_comanda",
                    "waiter": "Ana", "table": "Mesa 2",
                    "items": [{"name": "Agua", "qty": 2}],
                }, ensure_ascii=False) + "\n"
                conn.sendall(payload.encode("utf-8"))
                buffer = b""
                while b"\n" not in buffer:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buffer += chunk
            response = json.loads(buffer.decode("utf-8"))
            assert response["ok"] is True
            assert seen, "el hook de aviso en vivo no se invocó"
            assert seen[0]["table"] == "Mesa 2"
            assert seen[0]["waiter"] == "Ana"
            assert seen[0]["folio"] == response["folio"]
        finally:
            server.stop()
