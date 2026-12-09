"""Migraciones versionadas del esquema de la base de datos.

Cada versión del esquema vive en `MIGRATIONS[version]` y se aplica en orden
usando `PRAGMA user_version`, de modo que las actualizaciones nunca pierden
datos: un usuario con la v1 que instale la v2 solo ejecuta la migración 2.

Para añadir cambios en el futuro:
    1. Agregar la sentencia nueva a MIGRATIONS con la versión siguiente.
    2. NO modificar migraciones ya publicadas (deben quedar intactas).
"""
from __future__ import annotations

from typing import Callable

from app.core.database import Database

# --- Esquema inicial (v1) -------------------------------------------------
SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    sort        INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    name        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    price       REAL    NOT NULL CHECK (price >= 0),
    image       TEXT,
    available   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS ingredients (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    unit       TEXT    NOT NULL DEFAULT 'pza',
    stock      REAL    NOT NULL DEFAULT 0,
    min_stock  REAL    NOT NULL DEFAULT 0,
    cost       REAL    NOT NULL DEFAULT 0,
    updated_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Receta: insumos del inventario que consume cada producto
CREATE TABLE IF NOT EXISTS recipes (
    product_id    INTEGER NOT NULL REFERENCES products(id)    ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    quantity      REAL    NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (product_id, ingredient_id)
);

-- Sesiones de caja (apertura / corte)
CREATE TABLE IF NOT EXISTS cash_sessions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    opened_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    closed_at    TEXT,
    initial_fund REAL NOT NULL DEFAULT 0,
    counted      REAL,
    expected     REAL,
    difference   REAL,
    status       TEXT NOT NULL DEFAULT 'abierta',
    opened_by    TEXT,
    closed_by    TEXT,
    note         TEXT
);

-- Ventas (folio consecutivo por instalación)
CREATE TABLE IF NOT EXISTS sales (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    folio           INTEGER NOT NULL UNIQUE,
    datetime        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    order_type      TEXT    NOT NULL,           -- mesa | llevar | domicilio
    payment_method  TEXT    NOT NULL,           -- efectivo | tarjeta | transferencia
    subtotal        REAL    NOT NULL,
    discount        REAL    NOT NULL DEFAULT 0,
    tax             REAL    NOT NULL DEFAULT 0,
    tip             REAL    NOT NULL DEFAULT 0,
    total           REAL    NOT NULL,
    paid            REAL    NOT NULL DEFAULT 0,
    change          REAL    NOT NULL DEFAULT 0,
    waiter          TEXT,
    customer        TEXT,
    cashier         TEXT,
    note            TEXT,
    cash_session_id INTEGER REFERENCES cash_sessions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS sale_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id      INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT    NOT NULL,
    unit_price   REAL    NOT NULL,
    quantity     REAL    NOT NULL DEFAULT 1,
    note         TEXT,                        -- ej. "sin cebolla"
    line_total   REAL    NOT NULL
);

-- Historial de movimientos de inventario (entradas, salidas, ventas, ajustes)
CREATE TABLE IF NOT EXISTS movements (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    datetime      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    type          TEXT    NOT NULL,           -- entrada | salida | venta | ajuste
    quantity      REAL    NOT NULL,           -- con signo (+ entra / − sale)
    stock_after   REAL    NOT NULL,           -- stock resultante (auditoría)
    unit_cost     REAL,
    note          TEXT,
    sale_id       INTEGER REFERENCES sales(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_products_category  ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_sales_datetime     ON sales(datetime);
CREATE INDEX IF NOT EXISTS idx_sales_session      ON sales(cash_session_id);
CREATE INDEX IF NOT EXISTS idx_sale_items_sale    ON sale_items(sale_id);
CREATE INDEX IF NOT EXISTS idx_movements_ing      ON movements(ingredient_id);
CREATE INDEX IF NOT EXISTS idx_movements_datetime ON movements(datetime);
"""

# --- v2: almacén avanzado (kardex completo, lotes con caducidad,
#     stock ideal, listas de compras y alertas atendidas/pospuestas) -----
SCHEMA_V2 = """
-- Lotes de inventario: cada entrada crea un lote con cantidad restante,
-- número de lote, fecha de caducidad (opcional) y costo.
CREATE TABLE lots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ingredient_id   INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    lot_number      TEXT    NOT NULL DEFAULT '',
    expiration_date TEXT,                     -- 'YYYY-MM-DD' (NULL = sin caducidad)
    quantity        REAL    NOT NULL DEFAULT 0,
    entry_date      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    unit_cost       REAL    NOT NULL DEFAULT 0,
    supplier        TEXT,
    movement_id     INTEGER REFERENCES movements(id) ON DELETE SET NULL
);

-- Kardex extendido: lote, proveedor, usuario y motivo estructurado.
-- (Las filas existentes conservan sus valores en NULL.)
ALTER TABLE movements ADD COLUMN lot_id INTEGER REFERENCES lots(id) ON DELETE SET NULL;
ALTER TABLE movements ADD COLUMN supplier TEXT;
ALTER TABLE movements ADD COLUMN user TEXT;
ALTER TABLE movements ADD COLUMN reason TEXT;

-- Insumos: stock ideal/reposición, días de aviso de caducidad propios
-- (0 = usa el valor global de Ajustes) y proveedor habitual.
ALTER TABLE ingredients ADD COLUMN ideal_stock REAL NOT NULL DEFAULT 0;
ALTER TABLE ingredients ADD COLUMN warning_days INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ingredients ADD COLUMN supplier TEXT NOT NULL DEFAULT '';

-- Listas de compras sugeridas con estado (pendiente | comprada)
CREATE TABLE shopping_lists (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    datetime   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    status     TEXT NOT NULL DEFAULT 'pendiente',
    note       TEXT
);

CREATE TABLE shopping_list_items (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    list_id        INTEGER NOT NULL REFERENCES shopping_lists(id) ON DELETE CASCADE,
    ingredient_id  INTEGER REFERENCES ingredients(id) ON DELETE SET NULL,
    name           TEXT    NOT NULL,
    quantity       REAL    NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    unit           TEXT    NOT NULL DEFAULT 'pza',
    estimated_cost REAL    NOT NULL DEFAULT 0,
    supplier       TEXT,
    checked        INTEGER NOT NULL DEFAULT 1
);

-- Alertas atendidas o pospuestas (no vuelven a notificar mientras la
-- condición no cambie: mismo stock, mismos días restantes, etc.)
CREATE TABLE alert_dismissals (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_key          TEXT NOT NULL UNIQUE,
    kind               TEXT NOT NULL,
    condition_snapshot TEXT,
    dismissed_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    snooze_until       TEXT
);

CREATE INDEX IF NOT EXISTS idx_lots_ingredient ON lots(ingredient_id);
CREATE INDEX IF NOT EXISTS idx_lots_expiration ON lots(expiration_date);
CREATE INDEX IF NOT EXISTS idx_movements_lot   ON movements(lot_id);
CREATE INDEX IF NOT EXISTS idx_movements_type  ON movements(type);
CREATE INDEX IF NOT EXISTS idx_slist_items     ON shopping_list_items(list_id);
"""

# Cada migración: {versión: [sentencias SQL]} — solo añadir versiones nuevas
# --- v3: tipos de insumo + comandas de meseros (red / APK Android) --------
SCHEMA_V3 = """
ALTER TABLE ingredients ADD COLUMN itype TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS comandas (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    folio      INTEGER NOT NULL UNIQUE,
    waiter     TEXT    NOT NULL DEFAULT '',
    table_name TEXT    NOT NULL DEFAULT '',
    note       TEXT    NOT NULL DEFAULT '',
    items      TEXT    NOT NULL DEFAULT '[]',
    status     TEXT    NOT NULL DEFAULT 'pendiente'
               CHECK (status IN ('pendiente','en_preparacion','lista','entregada','cancelada')),
    device     TEXT    NOT NULL DEFAULT '',
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_comandas_status ON comandas(status, id);
"""

# --- v4: mesas del restaurante (compartidas con la APK Android) ----------
SCHEMA_V4 = """
CREATE TABLE IF NOT EXISTS dining_tables (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    seats      INTEGER NOT NULL DEFAULT 4,
    active     INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""

# --- v5: clientes y puntos de fidelidad (1 punto por cada $100 = $1) -----
# `customer_points` es el historial (kardex de puntos); `customers.points`
# es el balance actual. Las ventas guardan la instantánea impresa en el
# ticket (points_earned / points_balance).
SCHEMA_V5 = """
CREATE TABLE IF NOT EXISTS customers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    phone        TEXT    NOT NULL DEFAULT '',
    notes        TEXT    NOT NULL DEFAULT '',
    points       INTEGER NOT NULL DEFAULT 0,
    earned_total INTEGER NOT NULL DEFAULT 0,
    active       INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_customers_phone
    ON customers(phone) WHERE phone <> '';
CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name);
CREATE TABLE IF NOT EXISTS customer_points (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    sale_id     INTEGER REFERENCES sales(id) ON DELETE SET NULL,
    delta       INTEGER NOT NULL,
    balance     INTEGER NOT NULL,
    concept     TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_customer_points
    ON customer_points(customer_id, id);
ALTER TABLE comandas ADD COLUMN customer_id INTEGER REFERENCES customers(id);
ALTER TABLE sales ADD COLUMN customer_id INTEGER REFERENCES customers(id);
ALTER TABLE sales ADD COLUMN points_earned INTEGER NOT NULL DEFAULT 0;
ALTER TABLE sales ADD COLUMN points_balance INTEGER NOT NULL DEFAULT 0;
"""

# --- v6: meseros (identidad para la APK de comandas y ventas) -----------
# El PIN de cada mesero se guarda con SHA-256 + sal (código operativo de
# 4-6 dígitos, no es la clave maestra); la APK lo envía con la comanda.
SCHEMA_V6 = """
CREATE TABLE IF NOT EXISTS waiters (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    pin_hash   TEXT    NOT NULL DEFAULT '',
    pin_salt   TEXT    NOT NULL DEFAULT '',
    active     INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
ALTER TABLE comandas ADD COLUMN waiter_id INTEGER REFERENCES waiters(id);
"""

SCHEMA_V7 = """
ALTER TABLE waiters ADD COLUMN role TEXT NOT NULL DEFAULT 'mesero';
"""

# --- v8: último usuario de cocina que avanzó la comanda -----------------
# `kitchen_id`/`kitchen_user` son SOLO informativos («quién la atendió»):
# cambiar el estado NO convierte a cocina en propietario de la comanda.
SCHEMA_V8 = """
ALTER TABLE comandas ADD COLUMN kitchen_id INTEGER REFERENCES waiters(id);
ALTER TABLE comandas ADD COLUMN kitchen_user TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_comandas_waiter ON comandas(waiter_id);
CREATE INDEX IF NOT EXISTS idx_comandas_kitchen ON comandas(kitchen_id);
"""

# --- v9: propietario inequívoco de cada comanda (APK 1.1) ---------------
# `created_by_id`/`created_by_role` = usuario AUTENTICADO de la APK que CREÓ
# la comanda. Es la única base para «restablecer datos de un usuario» y para
# borrar su historial al eliminarlo. `waiter_id` NO sirve para eso: la PC
# puede crear comandas manuales asignándolas a un mesero.
# Compatibilidad: las comandas existentes quedan con created_by_id NULL
# (propietario no determinable con seguridad) y NUNCA se borran por usuario.
# Los IDs de `waiters` son AUTOINCREMENT: SQLite no los reutiliza.
SCHEMA_V9 = """
ALTER TABLE comandas ADD COLUMN created_by_id INTEGER;
ALTER TABLE comandas ADD COLUMN created_by_role TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_comandas_created_by ON comandas(created_by_id);
"""

# --- v10: proveedores y gastos operativos (módulos de Administración) ----
# `ingredients.supplier` (texto libre) se conserva tal cual: el catálogo de
# proveedores se siembra con los nombres ya capturados para no perder datos.
SCHEMA_V10 = """
CREATE TABLE IF NOT EXISTS suppliers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    contact    TEXT    NOT NULL DEFAULT '',
    phone      TEXT    NOT NULL DEFAULT '',
    email      TEXT    NOT NULL DEFAULT '',
    category   TEXT    NOT NULL DEFAULT '',
    notes      TEXT    NOT NULL DEFAULT '',
    active     INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
INSERT OR IGNORE INTO suppliers (name)
    SELECT DISTINCT trim(supplier) FROM ingredients
    WHERE trim(COALESCE(supplier, '')) <> '';
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT    NOT NULL DEFAULT (date('now', 'localtime')),
    concept     TEXT    NOT NULL,
    category    TEXT    NOT NULL DEFAULT 'Otros',
    amount      REAL    NOT NULL CHECK (amount > 0),
    method      TEXT    NOT NULL DEFAULT 'efectivo',
    supplier_id INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
    notes       TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date);
"""

# --- v11: modificadores de productos («Arma tu pasta» estilo Loyverse) ----
# Grupos de modificadores reutilizables (Tamaño, Salsa, Proteína, Vegetales…)
# con opciones de precio libre (incluida la opción Individual/Familiar),
# vinculados a productos. Cada partida vendida guarda una INSTANTÁNEA en
# sale_item_modifiers para que el ticket/historial no cambie si el grupo se
# edita después.
SCHEMA_V11 = """
CREATE TABLE IF NOT EXISTS modifier_groups (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    min_select  INTEGER NOT NULL DEFAULT 0,
    max_select  INTEGER NOT NULL DEFAULT 1,   -- 0 = sin límite
    required    INTEGER NOT NULL DEFAULT 0,
    sort        INTEGER NOT NULL DEFAULT 0,
    active      INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS modifiers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id    INTEGER NOT NULL REFERENCES modifier_groups(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    price_delta REAL    NOT NULL DEFAULT 0,   -- puede ser negativo
    available   INTEGER NOT NULL DEFAULT 1,
    sort        INTEGER NOT NULL DEFAULT 0,
    UNIQUE (group_id, name)
);

CREATE TABLE IF NOT EXISTS product_modifier_groups (
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    group_id   INTEGER NOT NULL REFERENCES modifier_groups(id) ON DELETE CASCADE,
    sort       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (product_id, group_id)
);

-- Instantánea de lo elegido en cada partida (JSON). Tabla hija (en vez de
-- ALTER TABLE sale_items) para que la migración sea reejecutable.
CREATE TABLE IF NOT EXISTS sale_item_modifiers (
    sale_item_id   INTEGER PRIMARY KEY REFERENCES sale_items(id) ON DELETE CASCADE,
    modifiers_json TEXT    NOT NULL DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_modifiers_group ON modifiers(group_id, sort, id);
CREATE INDEX IF NOT EXISTS idx_pmg_product ON product_modifier_groups(product_id);
"""

# --- v12: secciones dentro de un grupo («todo en un solo grupo») ---------
# Un grupo puede contener secciones (Tamaño, Salsa, Proteína…), cada una con
# sus propias reglas (mín./máx./obligatoria). Las opciones sin sección usan
# las reglas del grupo (compatibilidad con grupos simples).
SCHEMA_V12 = """
CREATE TABLE IF NOT EXISTS modifier_sections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id    INTEGER NOT NULL REFERENCES modifier_groups(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    min_select  INTEGER NOT NULL DEFAULT 0,
    max_select  INTEGER NOT NULL DEFAULT 1,   -- 0 = sin límite
    required    INTEGER NOT NULL DEFAULT 0,
    sort        INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (group_id, name)
);

-- Vincula opción ↔ sección (1 opción pertenece, como máximo, a 1 sección)
CREATE TABLE IF NOT EXISTS modifier_section_options (
    section_id  INTEGER NOT NULL REFERENCES modifier_sections(id) ON DELETE CASCADE,
    modifier_id INTEGER NOT NULL PRIMARY KEY REFERENCES modifiers(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_msections_group ON modifier_sections(group_id, sort, id);
CREATE INDEX IF NOT EXISTS idx_mso_section ON modifier_section_options(section_id);
"""

# --- v13: catálogo independiente para el configurador de pastas ----------
# Las tablas v11/v12 se conservan para historial y respaldos.
SCHEMA_V13 = """
CREATE TABLE IF NOT EXISTS pasta_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    selection_mode TEXT NOT NULL DEFAULT 'multiple'
        CHECK (selection_mode IN ('single', 'multiple')),
    required INTEGER NOT NULL DEFAULT 0,
    sort INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE TABLE IF NOT EXISTS pasta_options (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES pasta_categories(id) ON DELETE CASCADE,
    name TEXT NOT NULL COLLATE NOCASE,
    price REAL NOT NULL DEFAULT 0 CHECK (price >= 0),
    available INTEGER NOT NULL DEFAULT 1,
    sort INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (category_id, name)
);
CREATE INDEX IF NOT EXISTS idx_pasta_options_category
    ON pasta_options(category_id, sort, id);
CREATE TABLE IF NOT EXISTS pasta_config_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);
"""

# --- v14: reglas completas de selección del configurador de pastas ------
SCHEMA_V14 = """
ALTER TABLE pasta_categories ADD COLUMN min_select INTEGER NOT NULL DEFAULT 0;
ALTER TABLE pasta_categories ADD COLUMN max_select INTEGER NOT NULL DEFAULT 0;
UPDATE pasta_categories
SET min_select = CASE WHEN required=1 THEN 1 ELSE 0 END,
    max_select = CASE WHEN selection_mode='single' THEN 1 ELSE 0 END;
"""

MIGRATIONS: dict[int, list[str]] = {
    1: [SCHEMA_V1],
    2: [SCHEMA_V2],
    3: [SCHEMA_V3],
    4: [SCHEMA_V4],
    5: [SCHEMA_V5],
    6: [SCHEMA_V6],
    7: [SCHEMA_V7],
    8: [SCHEMA_V8],
    9: [SCHEMA_V9],
    10: [SCHEMA_V10],
    11: [SCHEMA_V11],
    12: [SCHEMA_V12],
    13: [SCHEMA_V13],
    14: [SCHEMA_V14],
}


def run_migrations(db: Database, log: Callable[[str], None] | None = None) -> int:
    """Aplica las migraciones pendientes y devuelve la versión final.

    Es idempotente: si la base ya está actualizada, no hace nada.

    Nota técnica: `executescript` de sqlite3 hace COMMIT implícito antes de
    ejecutar, por lo que la atomicidad se logra incluyendo BEGIN/COMMIT
    DENTRO del propio script (una transacción por versión de migración).
    """
    logger = log or (lambda msg: print(f"[migraciones] {msg}"))
    current = db.user_version()
    for version in sorted(MIGRATIONS):
        if version <= current:
            continue
        logger(f"Aplicando migración v{version}…")
        migration_sql = list(MIGRATIONS[version])
        # Algunas pruebas/instalaciones pueden tener el esquema más reciente
        # pero un user_version antiguo (p. ej. al reconstruir una migración).
        # La v14 agrega columnas de forma condicional para ser reejecutable.
        if version == 14:
            existing = {row["name"] for row in db.query("PRAGMA table_info(pasta_categories)")}
            migration_sql = []
            if "min_select" not in existing:
                migration_sql.append("ALTER TABLE pasta_categories ADD COLUMN min_select INTEGER NOT NULL DEFAULT 0;")
            if "max_select" not in existing:
                migration_sql.append("ALTER TABLE pasta_categories ADD COLUMN max_select INTEGER NOT NULL DEFAULT 0;")
            migration_sql.append("""
                UPDATE pasta_categories
                SET min_select = CASE WHEN required=1 THEN 1 ELSE 0 END,
                    max_select = CASE WHEN selection_mode='single' THEN 1 ELSE 0 END;
            """)
        script = (
            "BEGIN IMMEDIATE;\n"
            + "\n".join(migration_sql)
            + f"\nPRAGMA user_version = {version};\n"
            + "COMMIT;"
        )
        try:
            db.execute_script(script)
        except Exception:
            # Si falla, la transacción queda abierta: revertir y propagar
            try:
                db.conn.execute("ROLLBACK")
            except Exception:
                pass
            raise
        logger(f"Migración v{version} aplicada.")
    return db.user_version()
