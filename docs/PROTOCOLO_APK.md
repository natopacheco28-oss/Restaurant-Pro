# Protocolo PC ⇄ APK (meseros y cocina)

La **PC es la fuente de la verdad**: menú, fotos, personal, mesas y comandas
viven en la base de datos de la PC. La APK solo consulta (no guarda comandas
de forma permanente).

> Servidor: `app/core/network/comanda_server.py` · menú/fotos:
> `app/core/network/menu_sync.py` · pruebas: `tests/test_apk_v11.py`,
> `tests/test_menu_sync.py`, `tests/test_comandas.py`, `tests/test_waiters.py`.
> Cliente de pruebas: `scripts/comanda_client.py`. Seguridad:
> [`SEGURIDAD_APK.md`](SEGURIDAD_APK.md).

---

## 1. Transporte

| Concepto   | Valor |
|------------|-------|
| Conexión   | TCP a `IP_DE_LA_PC:5510` (configurable en **Ajustes → Cocina / Red**) |
| Formato    | **Una petición por conexión**: una línea JSON UTF-8 terminada en `\n` |
| Respuesta  | Una línea JSON UTF-8 terminada en `\n`; luego la PC cierra |
| Límite     | **Respuesta ≤ 64 KiB** (incluido el `\n`) — límite de la APK 1.1. Petición ≤ 64 KiB |
| Timeout    | APK: 10 s · PC: 10 s por conexión |
| Token      | Si hay token de conexión configurado, **toda** petición lleva `"token"`; si falta o no coincide: `{"ok":false,"message":"PIN incorrecto."}` |
| Roles      | Exactamente `"mesero"` o `"cocina"` |

Toda respuesta trae `"ok": true|false`; si es `false`, `"message"` legible.

### Detección automática (mDNS / DNS-SD)

La PC anuncia `_restaurantpro._tcp.local.` cuando el servidor ya escucha:
instancia `Restaurant Pro - <nombre>`, el **puerto real** configurado,
IPv4 locales y TXT exacto `app=restaurant-pro`, `protocol=2`. La APK
busca `_restaurantpro._tcp`, resuelve IP/puerto y luego usa **este mismo
protocolo TCP sin cambios**. El TXT indica compatibilidad, no autentica.
La conexión manual por IP:puerto sigue siendo válida. Detalles, firewall y
pruebas: [`DESCUBRIMIENTO_MDNS.md`](DESCUBRIMIENTO_MDNS.md).

### Detección por broadcast UDP (respaldo, PC por cable)

Si el router no pasa mDNS entre Ethernet y WiFi, la APK envía por UDP al
puerto **5510**, a `255.255.255.255` **y** al broadcast de su subred:
`{"action":"discover","app":"restaurant-pro"}`. La PC responde por UDP a la
IP:puerto de origen con
`{"app":"restaurant-pro","protocol":2,"name":"…","port":<tcp>,"ip":"…","ips":[…]}`.
La APK usa la **IP de origen** de la respuesta y el `port`, y verifica con
`ping`. Tampoco autentica. Detalles en
[`DESCUBRIMIENTO_MDNS.md`](DESCUBRIMIENTO_MDNS.md) §4 bis.

### Cómo se respeta el límite de 64 KiB
- **`comandas`**: si la lista no cabe, se omiten campos redundantes en este
  orden: `items_text`, `device`, `customer_phone`, `customer_points`,
  `kitchen_user`, `kitchen_id`, `created_by_role`, `created_by_id`,
  `customer_id`, `updated_at` y se agrega `"compact": true`. Se conservan
  siempre `id`, `folio`, `waiter`, `waiter_id`, `table_name`, `note`, `items`,
  `status`, `status_label`, `created_at`, `customer_name`. **Nunca se recorta
  la lista** (cocina retiraría comandas reales): si aun así no cabe, responde
  `ok:false` con un mensaje (requiere ≈ 150+ comandas activas con notas largas).
- **`menu`**: se omiten `categories`, luego `image_id` y `category_id`
  (`"compact": true`). Si aun así no cabe (≈ 700+ productos), `ok:false`.
- **`customers`** (búsqueda): se recorta la lista y se marca `"truncated": true`.
- **`product_image`**: Base64 ≤ 56 000 caracteres (respuesta ≈ 56 KB).
- **`images`** (v2): incluye miniaturas hasta ~62 KB; las demás van en `"deferred"`.

---

## 2. APK «Restaurant Pro Móvil 1.1»

### 2.1 `user_status` — ¿el usuario sigue registrado?
La APK lo consulta ≈ cada 15 s en primer plano.

```json
→ {"action":"user_status","user_id":42,"role":"mesero"}
← {"ok":true,"user_id":42,"role":"mesero","registered":true,"active":true}
← {"ok":true,"user_id":42,"role":"mesero","registered":false,"active":false}
```
- `registered` es `true` solo si existe un usuario con **ese id y ese rol**.
  Si en la PC se eliminó → `false`. Si se le cambió el rol → `false` para el
  rol anterior (debe volver a iniciar sesión con el nuevo).
- Un usuario **desactivado** sigue `registered:true` con `active:false`
  (no puede iniciar sesión, pero no se borró).
- `user_id: 0` (usuario genérico del modo libre): `registered:true` mientras
  la PC no tenga personal activo; `false` en cuanto se da de alta personal.
- Entrada inválida (id no numérico, rol desconocido) → `ok:false` **sin**
  campo `registered`: la APK no debe interpretarlo como eliminado.
- No requiere sesión vigente (responde aunque el usuario ya no exista).

### 2.2 `reset_user_data` — restablecer los datos de un usuario
```json
→ {"action":"reset_user_data","user_id":42,"role":"mesero","developer_pin":"1208"}
← {"ok":true,"deleted":true,"user_id":42,"role":"mesero","deleted_count":3,
   "message":"Datos eliminados correctamente."}
← {"ok":false,"message":"PIN de desarrollador incorrecto."}
```
Orden de validación: token de conexión → `user_id` numérico y ≠ 0 → rol
válido → bloqueo por intentos → PIN de desarrollador → usuario registrado
con ese id **y** ese rol. Después se borran sus datos propios **en una
transacción** y se responde **solo tras el COMMIT**.

- **No elimina la cuenta**: el usuario puede volver a iniciar sesión.
- **Idempotente**: si la respuesta se perdió y la APK reintenta, la PC vuelve
  a responder `ok:true, deleted:true` con `deleted_count: 0`, sin tocar datos
  de nadie más.
- **PIN de desarrollador**: se verifica contra el hash PBKDF2 del usuario
  maestro (`app/core/licensing.py`), no en texto plano. Tras **5 fallos** desde
  la misma IP se bloquea 60 s. Es independiente del token de conexión.
- Errores: `user_id` 0 («modo libre… no se puede restablecer»), usuario no
  registrado, rol incorrecto, PIN incorrecto/ausente, bloqueo temporal.

### 2.3 Fotos: `menu.image_available` + `product_image`
```json
→ {"action":"menu"}
← {"ok":true,"products":[{"id":12,"name":"Tacos","price":95.0,"category":"Comida",
     "image_available":true, "category_id":3, "image_id":"9c1e4f0a2b3d5e6f"}],
   "categories":[…], "menu_version":"…", "count":1}

→ {"action":"product_image","product_id":12}
← {"ok":true,"product_id":12,"image_base64":"/9j/4AAQSkZJRgABAQ…"}
← {"ok":false,"message":"Imagen no disponible."}
```
- `image_available` es `true` solo si la foto existe, es una imagen válida
  (JPEG/PNG/WebP/BMP/GIF) y está dentro de los límites de origen (≤ 40 MB,
  ≤ 60 MP). Si la generación de la miniatura falla, el siguiente `menu`
  devuelve `false`.
- Miniatura: **JPEG**, lado mayor **≤ 512 px**, **≤ 56 000 caracteres Base64**,
  sin prefijo `data:` ni saltos de línea. Si la foto no cabe a 512 px, se
  reduce la calidad (82→42) y luego el tamaño (448, 384… 64 px).
- Se cachea en `data/thumbs/<huella>_512.jpg`. La primera generación se
  hace **en segundo plano** al pedir el menú, para que `menu` responda
  rápido aunque haya muchas fotos nuevas; `product_image` la genera al
  momento si aún no existe.
- Las fotos se administran en **Catálogo → producto → Imagen**. Al guardar,
  la PC copia la foto a `data/imgs/productos/` (ruta portable), así no se
  pierde si el archivo original se mueve.

### 2.4 `comandas` — sincronización de cocina
```json
→ {"action":"comandas","exclude_delivered":true,"since_id":0}
← {"ok":true,"full":true,"count":7,"comandas":[…],"menu_version":"…"}
```
- **Foto completa** (`since_id` 0 + `exclude_delivered`): devuelve **todas**
  las comandas activas (`pendiente`, `en_preparacion`, `lista`) con su estado
  actual, sin el límite de 80. La APK debe reemplazar su lista con esta
  respuesta: así retira las comandas borradas en la PC y refleja cambios de
  otros dispositivos.
- **Incremental** (`since_id` > 0): igual que antes — solo comandas con
  `id > since_id`, máximo 80.
- Sin `exclude_delivered` y `since_id` 0: igual que antes (máximo 80).

---

## 3. Propiedad de los datos (restablecer / eliminar usuario)

### Qué es «dato propio» de un usuario
Hoy el único registro que crea un usuario desde la APK es la **comanda**.
Su propietario es `comandas.created_by_id` (+ `created_by_role`), agregado en
la **migración v9**. Se llena así al recibir `new_comanda`:

1. `user_id` de la petición (usuario activo; si se envía `role`, debe
   coincidir) → propietario.
2. Si no, el mesero identificado en la propia comanda: `waiter_id` válido, o
   nombre + PIN verificado.
3. Si no, el usuario que inició sesión desde ese dispositivo, **solo si** la
   comanda no nombra a otro mesero.
4. Si nada de lo anterior aplica (texto libre, PC) → **sin propietario**.

### Qué NO se borra nunca al restablecer/eliminar a un usuario
| Registro | Motivo |
|----------|--------|
| Comandas creadas en la PC (aunque estén asignadas a ese mesero) | Las creó la PC, no el usuario |
| Comandas que cocina solo avanzó de estado | Cambiar el estado no da propiedad (`kitchen_id` es informativo) |
| Comandas anteriores a la migración v9 (`created_by_id` NULL) | Propietario no determinable con seguridad |
| Mesas, clientes y puntos, catálogo | Datos compartidos |
| Ventas cobradas | Registro contable; conservan el nombre del mesero |

Las comandas antiguas sin propietario pueden limpiarse manualmente desde la
PC con **Ctrl+P → Reinicio parcial de datos operativos** (afecta a todos).

### Eliminar un usuario desde la PC (Ajustes → Personal → 🗑)
En **una transacción**: borra sus comandas propias, limpia las referencias
`waiter_id`/`kitchen_id` en comandas ajenas (conservan el nombre en texto) y
elimina la cuenta. A partir de ahí `user_status` → `registered:false`, y
cualquier otra acción con su `user_id` responde
`{"ok":false,"session_revoked":true}`.

### IDs estables
`waiters.id` es `INTEGER PRIMARY KEY AUTOINCREMENT`: SQLite **no reutiliza**
un id aunque se borre el usuario (ni con el «Restablecer TODO», que vacía la
tabla sin reiniciar `sqlite_sequence`). Caso límite documentado: **restaurar
un respaldo antiguo** devuelve el contador al valor del respaldo; tras
restaurar, conviene que las APK vuelvan a iniciar sesión.

---

## 4. Acciones existentes (sin cambios incompatibles)

| Acción | Petición | Respuesta |
|--------|----------|-----------|
| `ping` | — | `app`, `version`, `protocol: 2`, `menu_version` |
| `register_device` | `role`, `waiter?`, `pin?` | `ok`, `waiter?` |
| `waiters` | `role?` | `waiters:[{id,name,role,needs_pin}]` |
| `login` | `role`, `user`, `pin` | `user:{id,name,role}`, `menu_version`, `protocol` |
| `menu` | — | productos (`id,name,price,category` + nuevos campos) |
| `categories` | — | `categories:[{id,name,sort}]` (*antes fallaba siempre con «Error interno»; corregido*) |
| `new_comanda` | `user_id?`, `waiter_id?`/`waiter`+`pin`, `table`, `note`, `items:[{product_id,name,qty,note}]`, `customer?`/`customer_id?` | `folio`, `id`, `customer?` |
| `comandas` | `status?`, `since_id?`, `exclude_delivered?` | `comandas:[…]`, `menu_version` (+`full`,`count`) |
| `set_status` | `id`, `status`, `role?`, `user_id?` | `folio`, `status` |
| `tables` / `add_table` / `set_table` | … | mesas |
| `customers` | `search?` | `customers:[{id,name,phone,points}]` |

Protocolo v2 adicional (opcional): `sync`, `image`, `images` — ver §5.

---

## 5. Protocolo v2: menú versionado (opcional, para futuras versiones)

- `menu_version` (huella de 16 hex de todo el menú visible) viene en `login`,
  `ping`, `comandas`, `menu` y `sync`. Si cambia, el menú cambió.
- `{"action":"sync","menu_version":"<la que tiene la APK>"}` →
  `{"changed":false}` o el menú completo con `"changed":true`.
- `{"action":"image","product_id":5,"size":256}` → `{"image_id","mime","size","data"}`.
- `{"action":"images","product_ids":[…≤30],"size":256}` →
  `{"images":[…],"missing":[…],"deferred":[…]}` (respetando 64 KiB).

Flujo sugerido: al abrir/iniciar sesión y cuando cambie `menu_version`,
llamar `sync`; descargar solo las miniaturas cuyo `image_id` no esté en caché.

---

## 6. Probar desde una PC de la red

```bash
python scripts/comanda_client.py 192.168.1.10 ping
python scripts/comanda_client.py 192.168.1.10 menu
python scripts/comanda_client.py 192.168.1.10 sync
python scripts/comanda_client.py 192.168.1.10 imagen --producto 5 --guardar taco.jpg
```
