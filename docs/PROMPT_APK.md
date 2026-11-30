# Prompt para desarrollar la APK (Restaurant-Pro-APK)

> ⚠️ **Nota:** la APK real es «Restaurant Pro Móvil 1.1», cuyo contrato
> (user_status, reset_user_data, product_image, image_available, respuestas
> ≤ 64 KiB) está implementado en la PC y documentado en
> [`PROTOCOLO_APK.md`](PROTOCOLO_APK.md) — esa es la referencia vigente.
> Este prompt describe el protocolo v2 opcional (menú versionado).
>
> Copia TODO el bloque de abajo y pégalo como instrucción al agente/IA que
> trabaje en el repositorio `natopacheco28-oss/Restaurant-Pro-APK`.
> Está alineado con el software de PC (rama de Restaurant-Pro) y con
> `docs/PROTOCOLO_APK.md` (protocolo v2).

---

```text
Eres un desarrollador Android senior. Trabajas en el repositorio
natopacheco28-oss/Restaurant-Pro-APK (hoy solo tiene un README). Construye la
APK «Restaurant Pro — Meseros y Cocina» que se conecta por red local (WiFi)
al software de escritorio Restaurant Pro (Windows, Python). La PC es la ÚNICA
fuente de la verdad: menú, fotos, personal, mesas y comandas viven en la PC;
la APK solo guarda una caché local y se sincroniza. Toda la interfaz en
ESPAÑOL (México).

==================================================================
1. STACK OBLIGATORIO
==================================================================
- Kotlin, Jetpack Compose (Material 3), minSdk 24, targetSdk actual.
- Corrutinas (Dispatchers.IO para red), ViewModel + StateFlow, arquitectura
  por capas: data (red + caché) / domain / ui.
- Persistencia: DataStore (sesión y ajustes) + Room (menú, categorías,
  historial local de comandas). Miniaturas como archivos en
  filesDir/thumbs/<image_id>.jpg; mostrarlas con Coil desde archivo.
- Permisos: INTERNET y ACCESS_NETWORK_STATE. NO hay HTTP: es TCP crudo.
- Sin librerías de red HTTP (Retrofit/OkHttp no aplican). Usar java.net.Socket.

==================================================================
2. TRANSPORTE (exacto, no cambiar)
==================================================================
- TCP a IP_DE_LA_PC:PUERTO (por defecto 5510). La IP y el puerto los
  configura el usuario en la pantalla «Conexión» (la PC los muestra en
  Ajustes → Cocina / Red).
- UNA petición por conexión: abrir socket → enviar UNA línea JSON UTF-8
  terminada en "\n" → leer UNA línea JSON terminada en "\n" → cerrar.
- Las respuestas pueden ser GRANDES (miniaturas en base64): leer con
  BufferedReader.readLine() (hasta "\n"), nunca con un solo read().
- Timeouts: connect 8 s, lectura 15 s. Tamaño de petición < 64 KB.
- PIN de red opcional: si el usuario lo configuró, TODA petición lleva
  "token": "<PIN>".
- Toda respuesta trae "ok": true|false; si ok=false trae "message" (mostrarlo
  tal cual en un Snackbar/diálogo).
- Tras el login, TODA petición debe llevar además:
  "role": "mesero"|"cocina", "user_id": <id del login>, "device_name": Build.MODEL

Implementa un único cliente:
  suspend fun rpc(body: JSONObject): JSONObject
que agregue token/role/user_id/device_name automáticamente y que, ANTES de
devolver, revise "session_revoked" (ver §4) de forma centralizada.

==================================================================
3. LOGIN (cada apertura de la app)
==================================================================
Pantallas: Conexión → Elegir rol (Mesero / Cocina) → Login → Inicio del rol.

a) Probar conexión: {"action":"ping"}
   ← {"ok":true,"app":"Restaurante Pro","version":"…","protocol":2,
      "menu_version":"…"}
   Si "protocol" < 2 o falta, mostrar aviso «Actualiza el software de la PC».

b) Lista de personal para el login:
   {"action":"waiters","role":"mesero"|"cocina"}
   ← {"ok":true,"waiters":[{"id":3,"name":"Ana López","role":"mesero",
      "needs_pin":true}]}
   Mostrarla como selector; pedir PIN (4–6 dígitos, teclado numérico) solo
   si needs_pin=true.

c) Login:
   {"action":"login","role":"mesero","user":"Ana López","pin":"1234"}
   ← {"ok":true,"user":{"id":3,"name":"Ana López","role":"mesero"},
      "menu_version":"a1b2c3d4e5f60718","protocol":2,"message":"¡Bienvenido…"}
   ← (PC sin personal) {"ok":true,"free_mode":true,"user":{"id":0,…},…}
   ← {"ok":false,"message":"PIN incorrecto."} / «Usuario no registrado…» /
     «… está registrado como cocina, no como mesero.»
   Guardar en DataStore: host, port, token, role, user_id, user_name.
   Si user.id == 0 (modo libre) NO enviar user_id.

d) INMEDIATAMENTE después del login exitoso (y en cada apertura de la app
   con sesión guardada): ejecutar syncMenu() (§5) ANTES de mostrar el menú.

==================================================================
4. SESIÓN REVOCADA (usuario eliminado/desactivado en la PC)  ← NUEVO
==================================================================
Si CUALQUIER respuesta trae "session_revoked": true
  ({"ok":false,"session_revoked":true,"message":"Tu usuario fue eliminado
    en la PC. Inicia sesión de nuevo."}):
  1. Detener polling y trabajos en segundo plano.
  2. BORRAR el historial local de comandas de ese usuario (Room) y la sesión
     (DataStore). Conservar host/puerto/token y la caché del menú.
  3. Navegar al Login (limpiando el back stack) y mostrar el "message".
La PC ya borró en su base de datos las comandas que ese usuario CREÓ
(las que cocina solo avanzó no son suyas y se conservan); la APK debe quedar
igual de limpia. Acciones que NUNCA revocan: ping, login, waiters,
register_device.

==================================================================
5. SINCRONIZACIÓN DEL MENÚ CON MINIATURAS  ← NUEVO
==================================================================
Concepto: "menu_version" = huella (16 hex) de todo el menú visible
(productos disponibles, nombre, precio, categoría, orden e imagen). Si
cualquier cosa cambia en la PC, la huella cambia. Viene en las respuestas
de login, ping, comandas, menu y sync.

syncMenu():
  → {"action":"sync","menu_version":"<versión en caché o vacío>"}
  ← sin cambios: {"ok":true,"changed":false,"menu_version":"…"}  → no hacer nada
  ← con cambios: {"ok":true,"changed":true,"menu_version":"…","count":N,
       "products":[{"id":5,"name":"Tacos al pastor","price":25.0,
                    "category":"Tacos","category_id":2,
                    "image_available":true,"image_id":"9c1e4f0a2b3d5e6f"}, …],
       "categories":[{"id":2,"name":"Tacos","sort":0}, …]}
  Pasos al recibir changed=true (en UNA transacción de Room):
   1. Reemplazar por completo productos y categorías (los que no vienen se
      eliminaron u ocultaron en la PC → quitarlos).
   2. Guardar la nueva menu_version SOLO después de que todo se guardó.
   3. Miniaturas: para cada producto con image_available=true cuyo
      thumbs/<image_id>.jpg NO exista, pedirlas en lotes de máx. 30:
        → {"action":"images","product_ids":[5,8,9],"size":256}
        ← {"ok":true,"images":[{"product_id":5,"image_id":"9c1e…",
             "mime":"image/jpeg","size":256,"data":"<base64>"}],
           "missing":[9],"deferred":[],"max_batch":30}
      Las que no quepan en 64 KiB llegan en "deferred": pedirlas después.
      Decodificar base64 (android.util.Base64.DEFAULT) y guardar como
      thumbs/<image_id>.jpg. "missing" = sin foto → ícono genérico.
      (Existe también {"action":"image","product_id":5,"size":256} para una.)
   4. Borrar de thumbs/ los archivos cuyo image_id ya no aparezca.
   5. Si falla la descarga de una miniatura, NO invalidar el menú: mostrar
      placeholder y reintentar en la siguiente sync.

Cuándo llamar syncMenu():
  - Al abrir la app con sesión guardada y tras cada login.
  - Siempre que una respuesta traiga "menu_version" distinta a la guardada
    (login, ping, comandas). El polling de comandas lo detecta en segundos.
  - Botón manual «Actualizar menú» (pull-to-refresh) en la pantalla de menú.
  - Al volver la app a primer plano (onResume / ProcessLifecycleOwner).
Evitar llamadas simultáneas (Mutex). Sin conexión: usar la caché y mostrar
un banner «Sin conexión con la PC — menú guardado».

UI del menú (mesero): pestañas/chips por categoría en el orden de "sort",
cuadrícula de tarjetas con miniatura cuadrada (AsyncImage desde archivo),
nombre y precio con formato $25.00; buscador por nombre.

==================================================================
6. ROL MESERO
==================================================================
- Mesas: {"action":"tables"} ← {"ok":true,"tables":[{"id":1,"name":"Mesa 1",
  "seats":4,"active":1}]}. Crear: {"action":"add_table","name":"Mesa 9",
  "seats":4}. Editar: {"action":"set_table","id":1,"name":"…","seats":6,
  "active":true}.
- Armar comanda: elegir mesa → tocar productos del menú (cantidad +/−,
  nota por producto) → nota general → cliente opcional → Enviar:
  {"action":"new_comanda","waiter_id":<user_id>,"user_id":<user_id>,
   "table":"Mesa 1","note":"","items":[{"product_id":5,
   "name":"Tacos al pastor","qty":2,"note":"sin cebolla"}],
   "customer":{"name":"Juan Pérez","phone":"9841234567"}}   (o "customer_id")
  ← {"ok":true,"folio":12,"id":40,"message":"Comanda #12 recibida en cocina.",
     "customer":{"id":4,"name":"Juan Pérez","points":30}}
  IMPORTANTE: enviar "waiter_id" (lo usa la PC para ligar la comanda al
  mesero) Y "user_id" (sesión: la PC registra al usuario como PROPIETARIO
  de la comanda y la borra si lo eliminan o restablecen).
- Clientes (fidelidad): {"action":"customers","search":"juan"} ←
  {"customers":[{"id":4,"name":"…","phone":"…","points":30}]}.
- Mis comandas: polling cada 5 s de {"action":"comandas",
  "exclude_delivered":true}, mostrar solo las que tengan waiter_id == mi id.
  Notificar cuando una pase a "lista".

==================================================================
7. ROL COCINA
==================================================================
- Polling cada 3–5 s: {"action":"comandas","exclude_delivered":true,
  "since_id":0} (refresco completo) ← {"ok":true,"comandas":[…],
  "menu_version":"…"}. Cada comanda: id, folio, waiter, table_name, note,
  items[{product_id,name,qty,note}], items_text, status, status_label,
  created_at, updated_at, customer_name, waiter_id, kitchen_id, kitchen_user.
- Tablero en columnas: Pendiente | En preparación | Lista. Botones por
  tarjeta para avanzar: pendiente → en_preparacion → lista → entregada
  (y «Cancelar» con confirmación).
- Avanzar estado (OBLIGATORIO enviar role y user_id: así la PC registra
  QUIÉN de cocina la atendió, solo como dato informativo: avanzar una
  comanda NO la hace propiedad de cocina):
  {"action":"set_status","id":<id de la comanda, NO el folio>,
   "status":"en_preparacion","role":"cocina","user_id":<mi id>}
  ← {"ok":true,"folio":12,"status":"en_preparacion","message":"…"}
- Sonido + vibración al llegar una comanda nueva (id no visto antes).
- Historial local de cocina (Room): lo que este usuario avanzó; se borra
  al recibir session_revoked.

==================================================================
8. ERRORES Y ROBUSTEZ
==================================================================
- Sin red / timeout: no crashear; banner de reconexión con reintento
  exponencial (2 s, 4 s, 8 s… máx. 30 s).
- "PIN incorrecto." en una acción que NO es login = PIN de red mal
  configurado → llevar a la pantalla Conexión.
- Toda llamada de red fuera del hilo principal; cancelar polling en onStop
  de la pantalla (o usar repeatOnLifecycle(STARTED)).
- Nunca guardar el PIN del usuario en texto plano tras el login (no hace
  falta: la sesión se mantiene con user_id).

==================================================================
9. PRUEBAS Y ENTREGA
==================================================================
- Pruebas unitarias con un servidor TCP falso (ServerSocket en un puerto
  libre) que verifique:
  a) syncMenu: changed=false no toca Room; changed=true reemplaza menú,
     guarda menu_version y descarga SOLO miniaturas faltantes en lotes ≤30;
     borra miniaturas huérfanas.
  b) Una respuesta de comandas con menu_version distinta dispara syncMenu.
  c) session_revoked en cualquier acción borra historial local + sesión y
     emite navegación a Login.
  d) set_status envía role="cocina" y user_id; new_comanda envía waiter_id
     y user_id.
  e) Lectura de respuestas > 1 MB en una sola línea.
- Prueba manual contra la PC real. En la PC (o cualquier equipo de la red)
  existe un cliente de referencia:
    python scripts/comanda_client.py <IP> ping
    python scripts/comanda_client.py <IP> sync
    python scripts/comanda_client.py <IP> imagen --producto 5 --guardar t.jpg
- Workflow de GitHub Actions que compile el APK debug y lo publique como
  artefacto. README en español con: cómo conectar a la PC, roles y la
  sincronización del menú.

Criterios de aceptación:
 1. Producto nuevo/cambiado/ocultado en la PC → aparece/cambia/desaparece en
    la APK, con su miniatura, al abrir la app o en ≤ 10 s si ya está abierta.
 2. Cambiar la foto en la PC → la APK baja SOLO esa miniatura nueva.
 3. Eliminar un mesero o usuario de cocina en la PC → su APK cierra sesión
    en la siguiente petición y queda sin historial local; sus comandas ya
    no aparecen en ninguna APK.
 4. La cocina avanza comandas y la PC muestra quién las atendió.
 5. Sin conexión la app sigue mostrando el menú en caché y no se cierra.
```
