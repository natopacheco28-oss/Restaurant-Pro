"""Correcciones: eliminar cliente con ventas/comandas (FOREIGN KEY) y la IP
única que se muestra en Ajustes → Cocina / Red."""
from __future__ import annotations

import pytest

from app.core.network import comanda_server
from app.core.network.comanda_server import best_lan_ip, is_lan_candidate
from app.core.services.comanda_service import ComandaService
from app.core.services.customer_service import CustomerService


# ----------------------------------------------------------------------
# Eliminar cliente referenciado por ventas y comandas
# ----------------------------------------------------------------------

def test_eliminar_cliente_con_ventas_y_comandas(db, bus, settings):
    customers = CustomerService(db, bus, settings)
    comandas = ComandaService(db, bus)
    ana = customers.register("Ana López", "9611111111")
    beto = customers.register("Beto Ruiz", "9622222222")
    customers.adjust_points(ana["id"], 15, "Bienvenida")
    db.execute("INSERT INTO cash_sessions (status) VALUES ('abierta')")
    db.execute(
        "INSERT INTO sales (folio, order_type, payment_method, subtotal, "
        "total, paid, change, cash_session_id, customer_id, points_earned) "
        "VALUES (1, 'mesa', 'efectivo', 200, 200, 200, 0, 1, ?, 2)",
        (ana["id"],))
    comanda = comandas.create_comanda(items=[{"name": "Agua", "qty": 1}],
                                      customer_id=ana["id"])
    other = comandas.create_comanda(items=[{"name": "Pan", "qty": 1}],
                                    customer_id=beto["id"])

    removed = customers.delete_customer(ana["id"])   # antes: FK constraint failed

    assert removed["name"] == "Ana López"
    assert db.one("SELECT COUNT(*) n FROM customers WHERE id = ?",
                  (ana["id"],))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM customer_points WHERE "
                  "customer_id = ?", (ana["id"],))["n"] == 0
    sale = db.one("SELECT * FROM sales WHERE folio = 1")
    assert sale is not None and sale["customer_id"] is None   # venta intacta
    assert sale["points_earned"] == 2 and sale["total"] == 200
    assert comandas.get_comanda(comanda["id"])["customer_id"] in (0, None)
    # Otro cliente y sus referencias no se tocan
    assert comandas.get_comanda(other["id"])["customer_id"] == beto["id"]
    assert customers.get_customer(beto["id"])["name"] == "Beto Ruiz"


def test_eliminar_cliente_inexistente(db, bus, settings):
    customers = CustomerService(db, bus, settings)
    with pytest.raises(Exception):
        customers.delete_customer(999)


# ----------------------------------------------------------------------
# Una sola IP útil para la APK
# ----------------------------------------------------------------------

@pytest.mark.parametrize("ip,ok", [
    ("192.168.1.20", True), ("10.0.0.5", True), ("172.16.4.2", True),
    ("127.0.0.1", False), ("169.254.10.3", False), ("0.0.0.0", False),
    ("8.8.8.8", False), ("no-ip", False), ("", False),
])
def test_is_lan_candidate(ip, ok):
    assert is_lan_candidate(ip) is ok


def test_best_lan_ip_prefiere_la_confirmada(monkeypatch):
    monkeypatch.setattr(comanda_server, "lan_ip", lambda: "192.168.1.20")
    assert best_lan_ip("192.168.0.50") == "192.168.0.50"
    assert best_lan_ip("") == "192.168.1.20"
    assert best_lan_ip("127.0.0.1") == "192.168.1.20"   # confirmada inválida


def test_best_lan_ip_descarta_virtuales_y_apipa(monkeypatch):
    monkeypatch.setattr(comanda_server, "lan_ip", lambda: "127.0.0.1")
    monkeypatch.setattr(comanda_server, "lan_ips", lambda: [
        "169.254.3.4", "192.168.56.1", "172.24.80.1", "192.168.1.20"])
    assert best_lan_ip() == "192.168.1.20"


def test_best_lan_ip_sin_red(monkeypatch):
    monkeypatch.setattr(comanda_server, "lan_ip", lambda: "127.0.0.1")
    monkeypatch.setattr(comanda_server, "lan_ips", lambda: ["127.0.0.1"])
    assert best_lan_ip() == "127.0.0.1"
