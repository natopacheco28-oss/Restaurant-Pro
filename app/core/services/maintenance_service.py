"""Mantenimiento de datos: borrado operativo con integridad garantizada.

`reset_operational_data` elimina TODA la información operativa en un orden
seguro de claves foráneas (hijos antes que padres) y reinicia el stock de
los insumos a 0 — el kardex es la fuente de la verdad del stock y, al
borrarse, no queda registro que lo respalde.

Se conserva: catálogo (categorías, productos, recetas), la definición de
los insumos, los ajustes (JSON) y la clave maestra.
"""
from __future__ import annotations

from pathlib import Path

# Orden de borrado seguro (referencias FK: hijos antes que padres):
#   movements referencia a sales (sale_id) y lots (lot_id)
#   sale_items referencia a sales · sales referencia a cash_sessions
WIPE_ORDER = (
    "alert_dismissals",
    "shopping_list_items",
    "shopping_lists",
    "movements",
    "lots",
    "sale_items",
    "sales",
    "cash_sessions",
)


# Orden de borrado TOTAL de fábrica (referencias FK: hijos antes que padres).
# Se ejecuta dentro de UNA transacción; las tablas quedan vacías pero el
# esquema intacto, así el programa sigue funcionando limpio («desde cero»).
FACTORY_WIPE_ORDER = (
    "expenses",             # referencia a suppliers
    "suppliers",
    "comandas",             # referencia a customers y waiters (RESTRICT)
    "customer_points",      # hija de customers
    "customers",
    "waiters",
    "sale_items",           # hija de sales
    "movements",            # hija de sales / lots / ingredients
    "lots",                 # hija de ingredients
    "recipes",              # hija de products / ingredients
    "shopping_list_items",  # hija de shopping_lists / ingredients
    "sales",                # hija de cash_sessions
    "shopping_lists",
    "cash_sessions",
    "products",
    "categories",
    "ingredients",
    "dining_tables",
    "alert_dismissals",
)


def factory_reset(ctx) -> dict[str, int]:
    """Deja el software como recién instalado (botón «restablecer TODO»).

    Borra menú/catálogo, clientes y puntos, personal de la APK, comandas,
    ventas, caja, inventario, compras y la configuración del negocio
    (nombre, logo, etc.). Además BORRA la clave maestra (edición) para que,
    al reiniciar, pida crear una nueva. Se conserva la licencia / inicio de
    sesión del negocio (license.json, vinculada al HWID) para no obligar a
    recrear el usuario con el que entran; si el software se mueve a otra PC,
    la licencia vuelve sola a las credenciales de fábrica por el HWID.
    Las tablas se truncan (no se borra el esquema) para que la aplicación
    siga funcionando, solo que vacía.
    """
    db = ctx.db
    counts: dict[str, int] = {}
    with db.transaction() as conn:
        for table in FACTORY_WIPE_ORDER:
            cursor = conn.execute(f"DELETE FROM {table}")
            counts[table] = cursor.rowcount if cursor.rowcount >= 0 else 0
    # Configuración del negocio y ajustes → valores de fábrica
    try:
        ctx.settings.reset_to_defaults()
    except Exception:
        pass
    # Dispositivos APK conectados (en memoria, no persistidos)
    server = getattr(ctx, "comanda_server", None)
    if server is not None:
        try:
            server._devices = {}
        except Exception:
            pass
        # Miniaturas del menú cacheadas para la APK (el menú ya no existe)
        try:
            sync = getattr(server, "_menu_sync", None)
            if sync is not None:
                for thumb in sync.thumbs_dir().glob("*.jpg"):
                    thumb.unlink(missing_ok=True)
        except Exception:
            pass
    # Clave maestra (edición): se BORRA para dejar el software «desde cero».
    # El inicio de sesión (licencia) se conserva a propósito.
    security = getattr(ctx, "security", None)
    if security is not None:
        try:
            fp = getattr(security, "file_path", None)
            if fp is not None and Path(fp).exists():
                Path(fp).unlink()
        except Exception:
            pass
        try:
            # Estado de sesión limpio: sin clave y modo edición cerrado.
            security.reset_session()
        except Exception:
            pass
    return counts


def reset_operational_data(db) -> dict[str, int]:
    """Borra ventas, órdenes, caja, kardex, lotes y listas; stock → 0.

    Todo dentro de una transacción (o no se borra nada). Devuelve un
    diccionario con la cantidad de filas eliminadas por tabla.
    """
    counts: dict[str, int] = {}
    with db.transaction() as conn:
        for table in WIPE_ORDER:
            cursor = conn.execute(f"DELETE FROM {table}")
            counts[table] = cursor.rowcount if cursor.rowcount >= 0 else 0
        # Sin kardex no hay base para el stock: reiniciar a cero
        conn.execute("UPDATE ingredients SET stock = 0")
    return counts
