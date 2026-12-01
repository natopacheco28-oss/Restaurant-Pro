# Restaurante Pro

**Punto de venta y administración para restaurantes en Windows** — con la misma
filosofía portable de ABCell Pro: un ejecutable, los datos junto a él y
respaldos locales. Interfaz gráfica moderna en **QML / Qt Quick**
(PySide6 + Qt Quick Controls + QtCharts, render acelerado por GPU) con Python
solo para la lógica de negocio, sobre **SQLite**.

![Build](https://github.com/natopacheco28-oss/Restaurant-Pro/actions/workflows/build.yml/badge.svg)

---

## ✨ Características

### 🧾 1. Caja (punto de venta)
- Cuadrícula de productos por categoría con búsqueda rápida.
- Carrito con cantidades, **notas por producto** («sin cebolla»), descuento
  (monto o %) y propina opcional (con % sugerido configurable).
- Tipo de pedido: **Mesa / Para llevar / A domicilio** (con cliente).
- Métodos de pago: **efectivo, tarjeta, transferencia**, con cálculo de cambio.
- **«Cobrar» abre la ventana de cobro y comanda**: con los productos del
  ticket se elige cliente (registrado o nuevo, alta automática), mesa,
  mesero y nota; al confirmar se cobra y la comanda («Pagada · venta #…»)
  llega a Cocina. Lo que ya se envió con «Comanda (F2)» no se repite.
- **Apertura y cierre de caja (corte)**: fondo inicial, ventas por método de
  pago, efectivo esperado y diferencia.
- Ticket impreso al cobrar y **reimpresión de tickets anteriores**.
- El inventario se descuenta automáticamente por las **recetas** ligadas.

### 📚 2. Catálogo
- Productos y categorías: nombre, precio, categoría, imagen opcional
  (se copia a `data/imgs`) y disponibilidad.
- **Receta opcional**: insumos del inventario que consume cada producto.
- Alta/edición/baja con confirmación y validación (nombre no vacío,
  precio ≥ 0, sin duplicados).
- Las tablas y listas se actualizan al instante **sin reiniciar** el programa.

### 👥 3. Clientes y puntos de fidelidad
- Pestaña **Clientes** (entre Catálogo y Almacén) para administrar clientes y
  sus datos: alta/edición/baja con nombre, teléfono y notas.
- **Puntos de fidelidad**: por cada $100 de compra el cliente gana 1 punto
  (1 punto = $1). Se consulta y ajusta el saldo manualmente desde la ficha
  del cliente (historial de puntos incluido).
- Los clientes se registran en automático al vender; aquí se gestionan a mano.

### 📦 4. Inventario (almacén con 5 vistas)
- **Insumos**: unidad, stock, mínimo, **ideal de reposición**, costo,
  proveedor e insignias de estado (Normal / Bajo / Agotado).
- **Kardex inmutable**: fecha/hora, insumo, tipo (entrada, salida, merma o
  desperdicio, ajuste, consumo por venta), cantidad, costo unitario, **lote**,
  proveedor, motivo y usuario. Los movimientos **no se editan ni se borran**
  (solo se corrigen con un ajuste). Filtrable por insumo, tipo, fechas y
  motivo, con **exportación a Excel/CSV**.
- **Por caducar**: cada entrada lleva **lote** y **fecha de caducidad**
  opcionales; días de aviso por insumo (o el global de Ajustes). Las salidas
  descuentan **primero el lote que caduca antes (PEPS/FEFO)**. Semáforo
  vencido (rojo) / próximo (naranja) / vigente (verde) con acciones rápidas:
  dar salida o marcar merma con su motivo.
- **Sin movimiento**: insumos con existencia sin salidas en X días
  (configurable, 30 por defecto) con días estancados, **valor inmovilizado**
  y sugerencia (promoción, menú del día, platillo especial o merma).
- **Compras**: lista de compras sugerida (stock ideal − stock, o mínimo × 2),
  editable, agrupada por proveedor con costo estimado, exportable a
  **Excel/CSV/PDF o impresora de tickets**, con historial y estado
  (pendiente/comprada) y **conversión de la lista en entradas con un clic**.
- Las entradas y salidas manuales requieren la clave maestra (modo edición,
  una vez por sesión).

### 🔔 Notificaciones del almacén
- Al abrir el programa y luego cada cierto tiempo (QTimer configurable,
  30 min por defecto) revisa stock bajo, por caducar/vencidos y sin movimiento.
- **Campana con contador** en la barra lateral (encima del engrane de
  Ajustes) que abre el centro de notificaciones (lista de alertas con «Ver» → va directo al insumo,
  «Posponer» 1 hora y «Atendida»).
- Resumen automático al abrir («Hoy: 3 por caducar, 5 en stock bajo»).
- Una alerta **atendida no vuelve** mientras la condición no cambie; una
  **pospuesta** reaparece al expirar.
- Opcional: **notificación de Windows (bandeja)** si el programa está
  minimizado.

### 📊 5. Estadísticas
- Ventas por día/semana/mes con filtro por **rango de fechas** (preajustes o
  fechas personalizadas).
- Productos más vendidos, ventas por método de pago, **ticket promedio** y
  ventas por hora.
- **Almacén**: tarjetas de valor del inventario, stock bajo, por caducar,
  merma del periodo y valor inmovilizado; gráficas de **merma por motivo**,
  **consumo por insumo** y **movimientos del kardex por día**.
- Gráficas **QtCharts** con estilo claro profesional.
- **Exportar a Excel** (multi-hoja) **o CSV**.

### 🔐 Seguridad — clave maestra
- Se configura en el **primer arranque** con un asistente de bienvenida
  (pedir y confirmar clave, entrada oculta).
- Se guarda **solo como hash PBKDF2-HMAC-SHA256 con sal** (200 000
  iteraciones) — nunca en texto plano.
- Para **editar Catálogo o Inventario** se pide la clave **una sola vez por
  sesión**, con indicador visible de «modo edición activo» y botón para
  bloquear de nuevo. Se bloquea automáticamente al cerrar el programa.
- Menú **oculto con `Ctrl+P`** (sin botón visible que lo delate): pide la
  **clave maestra** (modo edición) y, al desbloquear, abre el menú de
  mantenimiento con tres opciones:
  - **Cambiar la clave maestra** (la opción que ya existía).
  - **Restablecer TODO el software** («dejar desde cero»): borra menú/catálogo,
    clientes y puntos, personal de la APK, comandas, ventas, caja, inventario,
    compras y los datos del negocio; **borra la clave maestra** (edición) para
    dejarla desde cero y **conserva el inicio de sesión** (licencia) para
    seguir entrando con el usuario ya creado. Pide escribir «REINICIAR» para
    confirmar y crea un **respaldo de seguridad** antes de eliminar.
  - **Reinicio parcial de datos operativos** (escribir «BORRAR»): reinicia
    ventas, órdenes, sesiones de caja, kardex, lotes, listas de compras y
    alertas atendidas (el stock vuelve a 0), conservando catálogo, insumos y
    ajustes.
- Límite de intentos fallidos con **retraso progresivo** (1s → 2s → 4s… máx 60s).

> ¿Olvidaste la clave? No existe recuperación automática (por diseño). Para
> reconfigurar, cierra el programa y borra `data/security.json`; tus datos no
> se pierden, solo la clave.

### 💾 Datos portables
- Toda la información vive **junto al .exe**:

  ```
  RestaurantePro/
  ├── RestaurantePro.exe
  ├── data/
  │   ├── restaurante.db      ← base de datos SQLite
  │   ├── config.json         ← configuración (Ajustes)
  │   ├── security.json       ← hash de la clave maestra
  │   ├── imgs/               ← logo personalizado e imágenes de productos
  │   └── logs/               ← registros rotativos
  └── backups/                ← respaldos automáticos y manuales
  ```

- La ruta se detecta con `sys.executable` cuando está empaquetado, **no** con
  el directorio de trabajo.
- Si no hay permisos de escritura se muestra un mensaje claro sugiriendo mover
  el programa a `C:\RestaurantePro`.
- **Respaldo automático al cerrar** con fecha y hora en el nombre
  (`backup_20250101_120000_auto.db`), conservando los últimos **10**.
- Botones **«Respaldar ahora»** y **«Restaurar respaldo»** (con confirmación
  y copia previa de la base actual). Carpeta de respaldos configurable.
- **Migraciones de esquema versionadas** (`PRAGMA user_version`) para
  actualizar sin perder datos. La v2 añadió lotes con caducidad, kardex
  extendido, stock ideal, listas de compras y alertas atendidas — sin tocar
  los datos existentes.

### ⚙️ Ajustes
- Datos del restaurante: nombre, eslogan, teléfono, dirección, **RFC/dato
  fiscal**, redes sociales, **logo con vista previa**, políticas.
- Moneda, **porcentaje de impuesto**, **propina sugerida**, mensaje al pie del
  ticket — todo se refleja en los tickets impresos.
- **Inventario y alertas**: días de aviso de caducidad por defecto, días para
  considerar «sin movimiento», frecuencia de revisión de alertas, activar o
  desactivar cada tipo de notificación y notificaciones de Windows.
- **Tema oscuro elegante y tema claro**, conmutables desde la barra superior
  (botón ☾/☀) y recordados en la configuración. Paleta corporativa azul
  (#2563EB en claro / #3B82F6 en oscuro) aplicada de forma consistente en
  botones, tablas, formularios, gráficas y modales de la interfaz QML.
- Datos y respaldos (carpeta configurable, respaldar/restaurar, abrir carpeta).

### 📱 APK de meseros y cocina (Restaurant Pro Móvil 1.1)
- **Fotos del menú en la APK**: la foto que se asigna a cada producto en el
  Catálogo se copia a `data/imgs/productos/` y la APK recibe su miniatura
  (`image_available` en `menu` + acción `product_image`: JPEG ≤ 512 px,
  ≤ 56 000 caracteres Base64). Sin foto, la APK muestra una imagen genérica.
- **Usuario eliminado**: la APK consulta `user_status` cada ~15 s; si el
  usuario se eliminó en **Ajustes → Personal**, recibe `registered:false` y
  cierra la sesión. Al eliminarlo se borran, en una transacción, **solo las
  comandas que él creó desde la APK** (no las de otros, ni las creadas en la
  PC, ni las que cocina solo atendió, ni las ventas).
- **Restablecer datos de un usuario** (`reset_user_data`, desde la APK con
  el PIN de desarrollador): borra solo sus comandas propias y conserva la
  cuenta. Es seguro reintentarlo.
- **Cocina siempre sincronizada**: `comandas` con `since_id:0` devuelve
  todas las comandas activas para retirar las borradas y reflejar cambios.
- Todas las respuestas caben en **64 KiB** (límite de la APK).
- **Red automática**: la PC usa **solo sus IP reales** (Wi-Fi/Ethernet;
  nunca WSL, Hyper-V, VPN, VirtualBox… — esos solo salen en el log como
  «descartado») y se actualiza sola cada 5 s si cambia la IP. Se anuncia por
  mDNS como `_restaurantpro._tcp` («Restaurant Pro - <nombre de la PC>») con
  su puerto real y responde a la búsqueda por broadcast UDP 5510; la
  conexión manual sigue igual.
- **Puerto**: 5510; si otro programa lo ocupa usa 5511–5515 (en orden, sin
  guardarlo) y avisa. Si Restaurant Pro ya está abierto, no abre un segundo
  servidor y trae la ventana al frente.
- **Panel «Conexión con el teléfono»** (Configuración → Cocina / Red): IP :
  puerto grande, otras IP reales, semáforo de servidor, red
  (Privada/Pública), firewall y detección, con «Configurar firewall…» y
  «Marcar como Privada…» (siempre con confirmación y aviso UAC; el firewall
  nunca se desactiva).
- **Firewall**: reglas `netsh` «Restaurant Pro» (programa), «Restaurant Pro
  TCP» 5510-5515, «Restaurant Pro mDNS» UDP 5353 y «Restaurant Pro
  broadcast» UDP 5510, solo desde la red local. Las crea el instalador (casilla
  marcada por defecto) o el programa al iniciar si faltan. Detalles y
  pruebas: [`docs/DESCUBRIMIENTO_MDNS.md`](docs/DESCUBRIMIENTO_MDNS.md).
  Buscar desde otra PC: `python scripts/buscar_pc.py --broadcast --ping`.
- Protocolo exacto: [`docs/PROTOCOLO_APK.md`](docs/PROTOCOLO_APK.md) ·
  riesgos y propuestas de seguridad:
  [`docs/SEGURIDAD_APK.md`](docs/SEGURIDAD_APK.md). Para probar desde
  cualquier PC de la red: `python scripts/comanda_client.py <IP> menu`.

### 🖨️ Impresión de tickets
- Papel **58 mm (32 caracteres)** o **80 mm (48 caracteres)**, seleccionable.
- Impresión por la impresora de Windows vía **win32print RAW + ESC/POS**
  (logo en blanco y negro rasterizado, corte de papel y apertura de cajón
  opcionales) con **alternativa por QPrinter** y elección desde la lista de
  impresoras instaladas.
- Ticket con datos del restaurante, folio, fecha, mesero, tipo de pedido,
  productos alineados (cantidad × nombre + importe), notas, subtotal,
  impuesto, propina, total, pago, cambio y pie personalizado.
- Impresión **directa y sin ventanas** (impresora configurada →
  predeterminada de Windows → primera disponible), con **detección
  automática de papel 58/80 mm** y realineado del ticket al ancho real
  (sin recortes ni impresión «en escalera»). Botón **«Imprimir ticket de
  prueba (demo)»** con datos de demostración y **vista previa**.

### 🎨 Identidad visual
- Usa los archivos propios `assets/logo.png` y `assets/icon.ico` (generados a
  partir del logo oficial). El splash de arranque muestra el logo centrado
  sobre fondo limpio con **animación de aparición** (bootlogo). En el
  primer arranque el bootlogo **se cierra solo** antes del asistente, para
  que la ventana de configuración quede libre para escribir.

---

## 🚀 Desarrollo

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt
python main_qml.py              # interfaz QML (recomendada)
python main.py                  # interfaz clásica de widgets (legada)
```

Requisitos: **Python 3.11+**. La clave maestra se crea al desbloquear la
edición por primera vez (menú de usuario → «Desbloquear edición…»).

### Pruebas

```bash
pytest                          # 135 pruebas (servicios, puente QML, widgets, BD, tickets, respaldos)
python scripts/smoke_test.py    # importa todos los módulos de la app
python scripts/smoke_qml.py     # arranca la interfaz QML real (offscreen) y captura PNG
```

### Estructura del código

```
main_qml.py                 ← punto de entrada de la interfaz QML (recomendada)
main.py                     ← punto de entrada de la interfaz de widgets (legada)
app/
├── application.py          ← ensamblado de servicios + arranque legado
├── context.py              ← contenedor de servicios activos (ctx)
├── signals.py              ← bus de señales (actualización sin reiniciar)
├── bridge/                 ← PUENTE Python ⇄ QML (arquitectura modelo-vista)
│   ├── models.py           ← QAbstractListModel genérico + modelos por dominio
│   ├── controllers.py      ← QObject con @Slot/@Property/Signals (POS, catálogo,
│   │                          inventario, compras, estadísticas, ajustes,
│   │                          seguridad, alertas, tema claro/oscuro)
│   └── registry.py         ← install(ctx, engine): registra el puente en QML
├── qml/                    ← INTERFAZ GRÁFICA (Qt Quick / QML)
│   ├── Theme/              ← singleton del sistema de diseño (métricas)
│   ├── components/         ← botones, tablas, tarjetas, KPIs, modales, toasts…
│   └── pages/              ← MainWindow + páginas POS, Catálogo, Clientes,
│                              Almacén, Compras, Estadísticas y Ajustes (+ diálogos)
├── core/
│   ├── paths.py            ← rutas portables junto al .exe
│   ├── settings.py         ← configuración JSON con defaults fusionados
│   ├── database.py         ← SQLite (WAL, claves foráneas, transacciones)
│   ├── migrations.py       ← migraciones versionadas (v1 base + v2 almacén)
│   ├── export.py           ← exportación a CSV / Excel / PDF
│   ├── security.py         ← PBKDF2 + modo edición + retraso progresivo
│   ├── backup.py           ← respaldos con retención de 10
│   └── services/           ← catálogo, inventario (kardex/lotes), caja,
│                             listas de compras, alertas y estadísticas
├── printing/
│   ├── ticket_builder.py   ← texto del ticket alineado (32/48 caracteres)
│   ├── escpos.py           ← comandos ESC/POS + logo rasterizado
│   └── printer.py          ← win32print RAW y QPrinter
└── ui/                     ← (legado) interfaz de widgets: splash, asistente,
                               módulos y diálogos
```

**Arquitectura**: QML no contiene lógica de negocio — consume controladores
(`Pos`, `Catalog`, `Inventory`, `Stats`, `SettingsCtl`, `Security`, `Alerts`,
`T`) y modelos Qt expuestos por `app/bridge`; toda regla vive en
`app/core/services` (SQLite/transacciones), cubierta por pruebas. El bus de
señales (`app/signals.py`) mantiene las tablas de la UI sincronizadas al
instante. Referencia 1920×1080, funciona también en 1366×768 (mínimo
1100×700).

---

## 📦 Obtener el .exe (sin instalar Python)

GitHub Actions compila el ejecutable automáticamente:

1. **Push a `main`** (o ejecutar manualmente el workflow *«Restaurante Pro
   (tests + EXE de Windows)»* desde la pestaña **Actions**).
2. Al terminar, descarga el artefacto **RestaurantePro-Windows** de la
   misma ejecución: trae el **instalador** `RestaurantePro-Setup.exe` y el
   **ZIP portable**.
3. En cada **tag `v*`** (ej. `v1.0.0`) se crea además un **Release** con
   los dos archivos.

**Instalador (recomendado)**: `RestaurantePro-Setup.exe` pide permiso de
administrador, instala en `C:\RestaurantePro` y, con la casilla «Permitir
que los teléfonos se conecten a esta PC» (marcada por defecto), crea las
reglas del firewall. El desinstalador las quita. Se compila con Inno Setup
desde `installer/RestaurantePro.iss`.

El zip contiene la carpeta portable:

```
RestaurantePro.exe
_internal/…
```

Cópiala donde quieras (ej. `C:\RestaurantePro`) y ejecuta el `.exe`: las
carpetas `data/` y `backups/` se crean junto a él en el primer arranque.

---

## 🔧 Añadir una migración de esquema

En `app/core/migrations.py`, agrega una nueva versión **sin tocar las
anteriores**:

```python
MIGRATIONS[2] = ["""
ALTER TABLE products ADD COLUMN cost REAL NOT NULL DEFAULT 0;
"""]
```

Al abrir el programa se aplicará solo esa versión, conservando todos los datos.

---

## 🧾 Formato del ticket

```
            MI FONDA
       ¡Cocina hecha con amor!
        Tel: 961 123 4567
========================================
Folio: #000042
Fecha: 2025-06-15 13:45:00
Pedido: Mesa
Mesero: Ana
----------------------------------------
1 x Hamburguesa clásica            $120.00
  » sin cebolla
1 x Coca 500 ml                     $25.00
----------------------------------------
Subtotal                           $145.00
Descuento                           -$5.00
Impuesto (16%)                      $22.40
Propina                             $20.00
TOTAL                              $182.40
Pago (Efectivo)                    $200.00
Cambio                              $17.60
========================================
     ¡Gracias por su preferencia!
```

---

*Restaurante Pro v1.0.0 — hecho con PySide6, PySide6-Fluent-Widgets y SQLite.*
