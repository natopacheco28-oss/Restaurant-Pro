# Detección automática de la PC (mDNS / DNS-SD)

Restaurant Pro Móvil (APK) puede **encontrar la PC sin escribir la IP**. La
PC anuncia su servidor de comandas en la red local con mDNS/DNS-SD (lo mismo
que usan impresoras y Chromecast). **La conexión manual por IP y puerto sigue
funcionando igual** y es el respaldo cuando la red bloquea el anuncio.

> Código: `app/core/network/discovery.py` (anunciante) · integración:
> `app/core/network/comanda_server.py` · pruebas: `tests/test_discovery.py` ·
> herramienta de prueba: `scripts/buscar_pc.py`.

---

## 1. Qué se anuncia

| Campo | Valor |
|-------|-------|
| Tipo de servicio | `_restaurantpro._tcp.local.` (la APK busca `_restaurantpro._tcp`) |
| Nombre de instancia | `Restaurant Pro - <nombre>` — por defecto `Restaurant Pro - Caja`. Se cambia en **Configuración → Cocina / Red → Detección automática** |
| Puerto | El puerto **real** configurado del servidor de comandas (`comandas.port`, 5510 por defecto) |
| Host (SRV) | `restaurantpro-<nombre-del-equipo>.local.` |
| Direcciones (A) | Solo IPv4 locales utilizables (ver §2) |
| TXT | **Exactamente** `app=restaurant-pro` y `protocol=2` |

**Nunca se publican** PIN, token, usuarios, contraseñas, nombre del negocio,
productos ni comandas. El TXT solo indica compatibilidad del protocolo; **no
es autenticación**.

### Nombres repetidos (varias PCs)

Antes de anunciar, la PC pregunta en la red si el nombre ya existe. Si otra
PC ya usa `Restaurant Pro - Caja`, esta se anuncia como
`Restaurant Pro - Caja (2)` (luego `(3)`…) y Configuración muestra el aviso
«Otra PC ya usaba…». Lo recomendable es poner un nombre distinto en cada PC
(Caja, Barra, Terraza). Un anuncio viejo de la **misma** PC (mismo host) no
cuenta como repetido.

## 2. Direcciones IPv4 que se anuncian

- Primero la IP del adaptador con la ruta principal; luego los demás
  adaptadores con IPv4 privada (10.x, 172.16–31.x, 192.168.x).
- Se descartan: loopback `127.x`, `0.0.0.0`, APIPA `169.254.x` (adaptador sin
  DHCP o desconectado), multicast y direcciones públicas.
- Adaptadores virtuales (VirtualBox, VMware, Hyper-V/WSL `vEthernet`, Docker,
  VPN tipo Tailscale/ZeroTier) **solo se usan si no hay ningún adaptador
  real**, porque los teléfonos no los alcanzan. Excepción: la IP de la **ruta
  principal nunca se toma como virtual** (Ethernet puenteada por un
  conmutador de Hyper-V, redes de oficina 172.16–31.x).
- Con **Ethernet y WiFi a la vez** se anuncian **las dos**.
- Configuración → Cocina / Red muestra **todas** las IP utilizables con su
  tipo (Ethernet, WiFi, Red, Virtual), el nombre del adaptador, la
  «Recomendada» y la «Verificada» (a la que ya se conectó una APK).
- zeroconf se abre **solo en esas interfaces** y solo IPv4.
- **Cambios de red**: cada 15 s se revisan las direcciones. Si cambian (otro
  WiFi, se conecta/desconecta el cable), se retira el anuncio viejo y se
  publica el nuevo. Sin red utilizable el estado queda en «Sin red local IPv4
  utilizable; se reintentará…» y se vuelve a anunciar solo al regresar la red.

## 3. Ciclo de vida

| Momento | Qué pasa |
|---------|----------|
| Servidor TCP empieza a escuchar | Se anuncia (en un hilo aparte; la interfaz no se congela). **Nunca antes** de que el puerto acepte conexiones |
| El puerto no se pudo abrir | No se anuncia nada |
| Se detiene el servidor (botón «ACTIVO — detener») | Se retira el anuncio (paquetes de despedida) |
| Cambio de puerto / PIN (reinicio del servidor) | Se retira y se vuelve a anunciar con el puerto nuevo |
| Cambio del nombre o del interruptor de detección | Se re-anuncia o se retira, sin reiniciar el servidor TCP |
| Se cierra el programa | Se retira el anuncio y se cierran los sockets de zeroconf |
| Llamadas repetidas | No duplican: el anuncio solo cambia si cambia puerto, red o nombre |

Si el programa se cierra a la fuerza (Administrador de tareas, corte de luz)
no hay despedida: los teléfonos dejan de ver la PC cuando vence el registro
(hasta ~75 min según el sistema del teléfono). Al volver a abrir, la PC
re-anuncia con el mismo nombre.

## 4. Si mDNS no funciona

El servidor TCP y la conexión manual **siguen funcionando siempre**. En
Configuración → Cocina / Red se ve el estado y en el log (`data/logs`) queda
la línea `mDNS: …`:

| Estado | Mensaje |
|--------|---------|
| Publicado | «Anunciado como «Restaurant Pro - Caja» en 192.168.1.20 puerto 5510.» |
| Sin red | «Sin red local IPv4 utilizable; se reintentará al detectar una conexión.» |
| Error | «No se pudo anunciar en la red (…). Revisa el firewall (UDP 5353); la conexión manual por IP sigue funcionando.» (se reintenta cada 15 s) |
| Sin biblioteca | «Detección automática no disponible (falta la biblioteca zeroconf). Usa la conexión manual por IP.» |
| Desactivado | «Detección automática desactivada en Configuración (la conexión manual sigue activa).» |

Para desactivarlo: interruptor en Configuración, o variable de entorno
`RESTPRO_NO_MDNS=1` (uso técnico).

## 4 bis. Respaldo: búsqueda por broadcast UDP (PC por cable)

**Problema real**: con la PC conectada por **Ethernet** y el teléfono por
WiFi, muchos routers domésticos **no pasan multicast** (mDNS) entre el
puerto de cable y el WiFi. La PC queda invisible para mDNS aunque la IP y
el puerto funcionen. El **broadcast** sí pasa siempre (el router lo necesita
para ARP/DHCP).

Por eso, mientras el servidor está activo, la PC también escucha en
**UDP 5510** (fijo, aunque el puerto TCP se cambie):

```
APK → broadcast a UDP 5510 (a 255.255.255.255 Y al broadcast de su red,
      p. ej. 192.168.1.255):
      {"action":"discover","app":"restaurant-pro"}
      (también vale el texto RESTAURANT_PRO_DISCOVER)
PC  → respuesta UDP directa a la IP:puerto de origen:
      {"app":"restaurant-pro","protocol":2,"name":"Restaurant Pro - Caja",
       "port":5510,"ip":"192.168.1.40","ips":["192.168.1.40","10.0.50.7"]}
```

- `ip` es la IP de la PC **en la red del teléfono** (la interfaz por la
  que sale la respuesta). La **IP de origen** del datagrama es la misma y es
  la que la APK debe usar; luego verifica con `{"action":"ping"}` por TCP.
- Solo se responde a IP de origen **privadas** (o 127.0.0.1), con límite de
  10 respuestas cada 5 s por IP. Sin secretos ni datos del negocio.
- Usa el mismo interruptor «Detección automática» que mDNS.
- **Importante para la APK**: enviar también al broadcast de la subred. Si
  el teléfono usa los datos móviles como ruta principal (WiFi «sin
  internet»), `255.255.255.255` no sale por el WiFi; la dirección de
  broadcast de la red sí.
- Si el puerto UDP 5510 está ocupado (p. ej. otra copia del programa), se
  informa en Configuración y mDNS y la conexión manual siguen.

Código: `app/core/network/broadcast.py`. Probar desde una laptop de la
misma red: `python scripts/buscar_pc.py --broadcast --ping`.

## 5. Firewall de Windows

Se necesita permitir, **desde la red local**:

| Tráfico | Para qué |
|---------|----------|
| **TCP 5510** entrante (o el puerto configurado) | Comandas de la APK |
| **UDP 5353** entrante, multicast **224.0.0.251** | mDNS (anuncio y respuestas) |
| **UDP 5510** entrante | Búsqueda por broadcast (respaldo de mDNS) |

Windows suele marcar una conexión **Ethernet nueva como «Pública»**. Las
reglas de la versión anterior eran solo para perfiles Privado/Dominio y por
eso la APK seguía bloqueada con la PC por cable. Ahora valen en **cualquier
perfil**, pero **solo para equipos de la red local**: `LocalSubnet` más los
rangos privados 10.0.0.0/8, 172.16.0.0/12 y 192.168.0.0/16 (nunca desde
internet). Las reglas antiguas se detectan y se vuelve a ofrecer
configurarlas.

### Configuración asistida (con permiso del usuario)

El programa **nunca cambia el firewall en silencio**:

1. ~4 s después de abrir (solo Windows, con el servidor de comandas activo)
   revisa las reglas **sin permisos de administrador**. Si falta algo,
   muestra la ventana **«Permitir la conexión de la APK»** con lo que hará.
2. Solo si pulsas **Permitir**, Windows muestra su aviso de administrador
   (UAC). Si lo rechazas, no se cambia nada.
3. Se crean, en el grupo «Restaurant Pro», limitadas a **este programa** y
   a la **red local** (cualquier perfil):
   - «Restaurant Pro - comandas (TCP <puerto>)»
   - «Restaurant Pro - deteccion mDNS (UDP 5353)»
   - «Restaurant Pro - deteccion broadcast (UDP 5510)»
4. Si Windows guardó reglas de **bloqueo** para este programa (por pulsar
   «Cancelar» en su aviso la primera vez), se **desactivan** (no se borran),
   porque un bloqueo gana a cualquier permiso.
5. Si la red de la PC está como **Pública**, la ventana ofrece (casilla
   opcional, desmarcada) marcarla como **Privada**. Ya no es necesario para
   la APK.
6. Volver a aplicar reemplaza solo las reglas del grupo «Restaurant Pro»
   (no se duplican; no se tocan reglas de otros programas).

Opciones en **Configuración → Cocina / Red**: estado del firewall, botón
**Revisar**, botón **Configurar firewall…** y la casilla **«Preguntar al
iniciar»** (también «No volver a preguntar» en la ventana). Al cambiar el
puerto se revisa de nuevo, porque la regla TCP depende del puerto. Si la
carpeta del programa se mueve, la regla deja de coincidir con el .exe y se
vuelve a ofrecer.

Código: `app/core/network/firewall.py`. Pruebas: `tests/test_firewall.py`
(lógica) y `scripts/prueba_firewall_windows.py` (firewall real de Windows,
se ejecuta en CI con el EXE compilado y limpia todo al final).

### Manual (alternativa)

PowerShell como administrador, **solo si el dueño del equipo lo aprueba**:

```powershell
$red = "LocalSubnet","10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"
New-NetFirewallRule -DisplayName "Restaurant Pro - comandas (TCP 5510)" -Group "Restaurant Pro" -Direction Inbound -Protocol TCP -LocalPort 5510 -Profile Any -RemoteAddress $red -Action Allow
New-NetFirewallRule -DisplayName "Restaurant Pro - deteccion mDNS (UDP 5353)" -Group "Restaurant Pro" -Direction Inbound -Protocol UDP -LocalPort 5353 -Profile Any -RemoteAddress $red -Action Allow
New-NetFirewallRule -DisplayName "Restaurant Pro - deteccion broadcast (UDP 5510)" -Group "Restaurant Pro" -Direction Inbound -Protocol UDP -LocalPort 5510 -Profile Any -RemoteAddress $red -Action Allow
```

Un antivirus con firewall propio (ESET, Kaspersky, Norton…) puede requerir
su propia excepción: eso el programa no lo puede configurar.

## 6. Cómo probar (PC + APK en la misma red)

1. Abrir Restaurant Pro en la PC → **Configuración → Cocina / Red**:
   servidor **ACTIVO** y «Detección automática» encendida. Esperar el estado
   verde «Anunciado como … en <IP> puerto 5510».
2. Teléfono y PC en la **misma red** (mismo WiFi o el cable de la PC al mismo
   router). Datos móviles apagados en el teléfono si la APK lo requiere.
3. En la APK, buscar PCs: debe aparecer «Restaurant Pro - Caja». Elegirla e
   iniciar sesión con usuario y PIN como siempre.
4. Sin APK: desde otra PC/laptop de la red,
   `pip install zeroconf` y `python scripts/buscar_pc.py 10 --ping`
   (muestra nombre, IP, puerto, TXT y si el `ping` TCP responde). En Android
   también sirven apps de "Service Browser"/"Bonjour Browser".
5. **Cambio de puerto**: poner 5511 en Configuración → la APK/buscador debe
   ver el puerto 5511 en ~2 s. Volver a 5510.
6. **Detener el servidor**: la PC debe desaparecer de la lista (despedida).
7. **Cerrar el programa**: igual, desaparece.
8. **Cambio de red**: cambiar la PC de WiFi o desconectar/conectar el cable;
   en ≤ 15 s el estado debe mostrar la nueva IP.
9. **Conexión manual**: con la detección apagada, escribir IP y puerto en la
   APK → debe conectar igual que antes.

### Varias PCs en la misma red

- Poner un nombre distinto a cada una (Caja, Barra…). La APK debe listar
  todas; cada una con su IP y puerto.
- Si dos usan el mismo nombre, la segunda aparece como «… (2)» y muestra el
  aviso en Configuración.
- Cada PC tiene su propia base de datos: el mesero debe elegir la PC
  correcta (el anuncio no dice cuál es «la buena»; ver §7).

### Redes con aislamiento de clientes

Redes de invitados, hoteles, muchos WiFi «Guest» y algunos repetidores/mesh
activan **aislamiento de clientes (AP/client isolation)** o filtran multicast:
los equipos no se ven entre sí. En ese caso:

- **Ni la detección ni la conexión manual funcionarán** si el aislamiento
  bloquea todo el tráfico entre equipos; hay que usar la red principal (no la
  de invitados) o desactivar el aislamiento en el router.
- Si el router solo filtra multicast (IGMP snooping mal configurado,
  «Multicast to unicast» apagado), la detección falla pero la **conexión
  manual sí funciona**: usar la IP que muestra Configuración.
- Redes con varias subredes/VLAN: mDNS no cruza routers; la APK debe estar en
  la misma subred que la PC o usar conexión manual.

## 7. Seguridad

- mDNS **no verifica identidad**: cualquier equipo de la red puede anunciar
  `_restaurantpro._tcp` con cualquier nombre. El anuncio solo dice «aquí hay
  algo compatible»; no es una prueba de que sea tu PC.
- La conexión TCP **no va cifrada** (igual que antes). El inicio de sesión
  con usuario y PIN, y el PIN de red opcional, **no cambian ni se debilitan**.
- Recomendado: usar la red privada del negocio (con contraseña WPA2/WPA3),
  no una red abierta; nombres de PC reconocibles; la APK puede recordar la
  PC elegida y avisar si cambia.
- Más detalles: [`SEGURIDAD_APK.md`](SEGURIDAD_APK.md).

## 8. Empaquetado

- Dependencia: `zeroconf>=0.131` en `requirements.txt` (incluye `ifaddr`).
- `restaurante_pro.spec` agrega `collect_submodules("zeroconf")` + `ifaddr`
  (zeroconf trae módulos compilados que PyInstaller no detecta solo).
- CI (`.github/workflows/build.yml`): después de compilar, ejecuta el EXE con
  `RESTPRO_SELFTEST_MDNS=<archivo>`; el EXE importa zeroconf/ifaddr, arma el
  `ServiceInfo` real y sale con código 0 (sin abrir ventanas ni tocar datos).
  Si falta algo, la compilación falla.

## 9. Qué se probó y qué falta

**Probado (automático, Linux, en desarrollo y CI):**

- Registro con tipo, nombre, puerto configurado, host y direcciones exactas;
  TXT exacto sin secretos (aun con PIN configurado).
- Filtro de direcciones: loopback, 0.0.0.0, APIPA, públicas, virtuales solo
  como respaldo, adaptador desconectado.
- Publicar solo después de escuchar; no publicar si el puerto falla o el
  servidor está desactivado; retiro al detener y al cerrar; reinicio con
  puerto nuevo; sin duplicados en llamadas repetidas; cambio de red (manual y
  por revisión periódica); pérdida y regreso de red; hilo sin fugas.
- Fallos: error al registrar (firewall), falta de biblioteca — el servidor
  TCP sigue respondiendo `ping`.
- Nombre repetido (simulado y **real**) y anuncio viejo propio.
- **zeroconf real por loopback**: anunciar, encontrar con `ServiceBrowser`,
  resolver puerto/TXT/IP/host, segunda PC con nombre repetido → «(2)», y
  despedida al cerrar.

- Firewall (lógica): estado, puerto cambiado, .exe movido, reglas de
  bloqueo, reglas antiguas solo-privadas → se vuelven a ofrecer, red Pública
  ya no bloquea, cualquier perfil limitado a la red local, regla UDP 5510,
  comillas en rutas, UAC cancelado, error del script, aviso al iniciar solo
  cuando falta algo, «No volver a preguntar».
- Broadcast UDP (`tests/test_broadcast.py`): peticiones válidas/ inválidas,
  solo orígenes privados, límite por IP, respuesta sin secretos, puerto que
  sigue al de Configuración, sockets UDP reales, puerto ocupado, ciclo de
  vida con el servidor, un fallo del broadcast no rompe el TCP, puerto TCP
  exclusivo en Windows (`SO_EXCLUSIVEADDRUSE`).
- Lista de IP: Ethernet + WiFi + virtuales, Ethernet detrás de Hyper-V,
  redes 172.16–31.x, zona con cobertura de Windows (192.168.137.1).
- **LAN simulada real** (espacios de red de Linux unidos por un puente, como
  el switch de un router): «PC» 192.168.1.x y «teléfono» 192.168.1.23.
  mDNS y broadcast encuentran la PC y el `ping` TCP responde. Con el puente
  **sin multicast** (como un router que no pasa mDNS entre cable y WiFi):
  **mDNS falla y el broadcast sí la encuentra**. Cambio de IP de la PC sin
  reiniciar: re-anuncia sola. PC con dos redes: cada teléfono recibe la IP
  de su propia red. Sin ruta por defecto, `255.255.255.255` no sale y el
  broadcast de la subred sí (de ahí la recomendación para la APK).
- Firewall REAL de Windows en CI (runner con administrador): ver
  `scripts/prueba_firewall_windows.py`.

**Pendiente (requiere hardware real):**

- APK real en un teléfono Android encontrando la PC.
- EXE en Windows con red WiFi/Ethernet real y antivirus; el aviso UAC
  interactivo (en CI no hay escritorio para aceptarlo).
- Varias PCs Windows reales en la misma red.
- Cambio de WiFi/cable en Windows real.
- Routers reales con aislamiento de clientes / filtrado de multicast.
- La APK todavía no envía la búsqueda por broadcast: necesita el cambio
  descrito en §4 bis.
