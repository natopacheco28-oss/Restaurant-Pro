# Detección automática de la PC (mDNS / DNS-SD)

Restaurant Pro Móvil (APK) puede **encontrar la PC sin escribir la IP**. La
PC anuncia su servidor de comandas en la red local con mDNS/DNS-SD (lo mismo
que usan impresoras y Chromecast). **La conexión manual por IP y puerto sigue
funcionando igual** y es el respaldo cuando la red bloquea el anuncio.

> Código: `app/core/network/netinfo.py` (IP reales) ·
> `app/core/network/discovery.py` (anunciante) · integración:
> `app/core/network/comanda_server.py` · pruebas: `tests/test_red_real.py`,
> `tests/test_discovery.py` · herramienta de prueba: `scripts/buscar_pc.py`.

---

## 1. Qué se anuncia

| Campo | Valor |
|-------|-------|
| Tipo de servicio | `_restaurantpro._tcp.local.` (la APK busca `_restaurantpro._tcp`) |
| Nombre de instancia | `Restaurant Pro - <nombre>` — el nombre configurado en **Configuración → Cocina / Red → Detección automática**; si está vacío, el **nombre de la PC** (p. ej. `Restaurant Pro - DESKTOP-AB12`) |
| Puerto | El puerto en el que el servidor **escucha de verdad** (5510, o el alterno 5511–5515 si 5510 estaba ocupado; ver §2 bis) |
| Host (SRV) | `restaurantpro-<nombre-del-equipo>.local.` |
| Direcciones (A) | Solo las IPv4 **reales** de la PC, la principal primero (ver §2) |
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

## 2. IP reales de la PC (nunca virtuales)

La función `real_ipv4_addresses()` (`netinfo.py`) es la **única fuente** de IP
para el panel, el anuncio mDNS, la respuesta por broadcast y la IP
verificada guardada. En Windows lee los adaptadores con
**GetAdaptersAddresses** (alias, descripción, tipo, estado, puerta de enlace
y métrica); en otros sistemas o si falla, usa `ifaddr`/`psutil`.

**Se descartan direcciones**: `127.x`, `169.254.x` (APIPA), `0.0.0.0`,
broadcast, multicast `224.0.0.0/4`, CGNAT `100.64.0.0/10`, públicas e IPv6.
Solo quedan 10.x, 172.16–31.x y 192.168.x. **172.16–31.x no se descarta por
rango**: una red de oficina 172.20.x es válida.

**Se descartan adaptadores** desconectados, de tipo loopback/túnel, o cuyo
alias/descripción contiene: vEthernet, Hyper-V, WSL, Default Switch,
VirtualBox, VMware, Docker, Tailscale, ZeroTier, Hamachi, TAP-Windows,
Wintun, WireGuard, OpenVPN, Fortinet, Cisco AnyConnect, Npcap Loopback,
Loopback, Bluetooth. Única excepción: un adaptador de Hyper-V **con puerta de
enlace** es el Ethernet real puenteado por un conmutador externo y se usa
como «Ethernet».

Lo descartado **solo aparece en el log**, por ejemplo:

```
Red: IP elegida 192.168.1.35 (Wi-Fi, Wi-Fi) — tiene la puerta de enlace
Red: otra IP real 10.0.0.20 (Ethernet, Ethernet)
Red: descartado: vEthernet (WSL) 172.19.208.1 — virtual (vethernet)
Red: descartado: Loopback Pseudo-Interface 1 127.0.0.1 — loopback
```

Nunca se muestran en el panel, la lista, el diagnóstico, la ayuda, el
anuncio mDNS ni se guardan. Si una versión anterior guardó como «verificada»
una IP virtual, **se borra al iniciar**. El programa **no crea ni toca**
adaptadores de Windows (no hay código que cree adaptadores, VMSwitch,
NetNat, portproxy ni ICS, ni IP fijas de prueba) y **no desactiva ni borra**
adaptadores virtuales: solo los ignora.

**Orden (la primera es la grande del panel):**

1. La IP con la que **ya se conectó una APK** (verificada), si sigue siendo
   real.
2. Adaptadores con puerta de enlace: primero el que usa Windows para salir
   (ruta hacia 8.8.8.8), luego por métrica.
3. Las demás IP privadas reales (Wi-Fi/Ethernet antes que «otro»).
4. Ninguna: «Esta PC no está conectada al WiFi o cable del restaurante.»
   Debajo se explica el motivo **sin mostrar IP**: el módem no le dio
   dirección (DHCP, 169.254), el cable va a un equipo en modo puente
   (dirección de internet o 100.64), la tarjeta sin conexión, o ninguna
   tarjeta WiFi/cable. En el log queda todo lo leído («Red: diagnóstico» y
   «Red: leído …») para soporte.

**Red de seguridad** (solo si el filtro no dejó ninguna IP): se usa un
adaptador con la **puerta de enlace** de la PC y una IP privada válida
aunque su nombre o tipo parezcan virtuales (nunca WSL, Default Switch, VPN,
VirtualBox/VMware, Docker ni Bluetooth), o la IP de la ruta principal de
Windows si la lectura de adaptadores no la trajo.

**Cambios de red**: cada **5 s** (y al volver de suspensión) se recalculan.
Si cambian (otro WiFi, cable, nueva IP del router: .35 → .60) el panel, mDNS
y el broadcast se actualizan **sin reiniciar el servidor**. zeroconf se abre
solo en esas interfaces y solo IPv4.

## 2 bis. Puerto: 5510 y alternos 5511–5515

1. El servidor abre el puerto guardado (5510 por defecto) en `0.0.0.0` con
   `SO_EXCLUSIVEADDRUSE` (ningún otro programa puede compartirlo).
2. Si está ocupado, pregunta por `127.0.0.1` con un `ping`. Si responde
   **Restaurant Pro** (aunque tenga PIN), es otra copia abierta: muestra
   «Restaurant Pro ya está abierto en esta PC», **no abre un segundo
   servidor** y trae esa ventana al frente.
3. Si es otro programa (o Windows lo reservó: errores 10013/10048), prueba
   **5511, 5512, 5513, 5514, 5515** en ese orden. Nunca puertos al azar,
   nunca `bind(0)`, nunca menores de 1024. Aviso:
   «El puerto 5510 está ocupado por otro programa. Restaurant Pro usa el
   5512. Los teléfonos lo encuentran solos; si no aparece, escribe 5512 en
   'Puerto adicional' del teléfono.»
4. Si todos están ocupados: error claro, sin servidor.
5. El alterno **no se guarda**: al siguiente arranque se vuelve a intentar
   5510. Un puerto manual (1024–65535) se respeta; si queda fuera de
   5510–5515 se pide una regla de firewall extra y mDNS lo anuncia.

La PC deja que el teléfono cierre cada conexión primero, así no queda el
puerto en espera (TIME_WAIT) y reiniciar el servidor vuelve a abrir el mismo
puerto.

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
| Publicado | «Anunciado como «Restaurant Pro - Caja» en 192.168.1.20 puerto 5510.» (panel: «Activa en 192.168.1.20») |
| Sin red | «Sin red local IPv4 utilizable; se reintentará al detectar una conexión.» |
| Error | «No se pudo anunciar en la red (…). Revisa el firewall (UDP 5353); la conexión manual por IP sigue funcionando.» (se reintenta cada 5 s) |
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

Reglas (todas entrantes, perfiles **Privado y Público** —más Dominio en redes
de dominio— y **solo desde la red local**: `LocalSubnet`, 10.0.0.0/8,
172.16.0.0/12, 192.168.0.0/16; nunca desde internet):

| Regla | Qué permite |
|-------|-------------|
| «Restaurant Pro» | El programa `RestaurantePro.exe` |
| «Restaurant Pro TCP» | TCP **5510–5515** (puerto normal y alternos) |
| «Restaurant Pro mDNS» | UDP 5353 (detección automática) |
| «Restaurant Pro broadcast» | UDP 5510 (búsqueda por broadcast) |
| «Restaurant Pro TCP <n>» | Solo si se configura a mano un puerto fuera de 5510–5515 |

Comandos exactos (los usa el instalador y el botón «Configurar firewall…»):

```bat
netsh advfirewall firewall add rule name="Restaurant Pro" program=C:\RestaurantePro\RestaurantePro.exe dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
netsh advfirewall firewall add rule name="Restaurant Pro TCP" protocol=TCP localport=5510-5515 dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
netsh advfirewall firewall add rule name="Restaurant Pro mDNS" protocol=UDP localport=5353 dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
netsh advfirewall firewall add rule name="Restaurant Pro broadcast" protocol=UDP localport=5510 dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16
```

**El programa nunca desactiva el firewall** ni cambia nada sin permiso.

### Instalador

`RestaurantePro-Setup.exe` (Inno Setup, `installer/RestaurantePro.iss`) se
instala con permisos de administrador en `C:\RestaurantePro` (la carpeta
`data` queda junto al .exe, editable por los usuarios). Tiene la casilla
**«Permitir que los teléfonos se conecten a esta PC»**, marcada por defecto:
crea las cuatro reglas con `netsh` (borrando antes las del mismo nombre, sin
duplicar). El desinstalador las borra. Las líneas `netsh` del instalador se
comprueban en las pruebas contra el código del programa.

### Al iniciar el programa

1. ~4 s después de abrir (solo Windows, con el servidor activo) revisa las
   reglas **sin permisos de administrador**. Si falta algo, el panel muestra
   «Firewall: Falta permiso» con el botón **«Configurar firewall…»** y se
   abre la ventana «Permitir la conexión de la APK» (si no se pidió «No
   volver a preguntar»).
2. Solo si pulsas **Permitir**, Windows muestra su aviso de administrador
   (UAC). Si lo rechazas, no se cambia nada.
3. Se borran las reglas de versiones anteriores (grupo «Restaurant Pro» y
   «Restaurant Pro - …») y se crean las de la tabla. Reglas de **bloqueo**
   para este programa (por pulsar «Cancelar» en el aviso de Windows) se
   **desactivan**, no se borran.
4. El panel muestra el perfil de la red. Si es **Pública** ofrece **«Marcar
   como Privada…»** (`Set-NetConnectionProfile -NetworkCategory Private`,
   con confirmación y UAC). No es obligatorio: las reglas valen también en
   Pública.

Un antivirus con firewall propio (ESET, Kaspersky, Norton…) puede requerir
su propia excepción: eso el programa no lo puede configurar.

Código: `app/core/network/firewall.py`. Pruebas: `tests/test_firewall.py`
(lógica y comandos), `scripts/prueba_firewall_windows.py` y
`scripts/prueba_instalador_windows.py` (firewall real de Windows en CI,
limpian todo al final).

## 5 bis. Panel «Conexión con el teléfono»

En **Configuración → Cocina / Red**:

- Grande: **IP : puerto** con «(Wi-Fi)» o «(Ethernet)».
- «Otras direcciones de esta PC» (plegable): las demás IP **reales**.
- Semáforo: Servidor escuchando (Sí/No y puerto) · Red «Privada» /
  «Pública (puede bloquear al teléfono)» · Firewall «Permitido» / «Falta
  permiso» · Detección automática «Activa en <ip>» / «No disponible (el
  teléfono la buscará igual por escaneo)».
- Ayuda: «En el teléfono, la línea 'Este teléfono: …' debe empezar igual
  (192.168.1.x). Si no, el teléfono está en otra red (por ejemplo, red de
  invitados).» y «Para que la IP no cambie nunca, reserva esta IP para la PC
  en el router (reserva DHCP).»

## 6. Cómo probar (PC + APK en la misma red)

1. Abrir Restaurant Pro en la PC → **Configuración → Cocina / Red**:
   servidor **ACTIVO**; en «Conexión con el teléfono» los cuatro puntos en
   verde (o la red en naranja si es Pública).
2. Teléfono y PC en la **misma red** (mismo WiFi o el cable de la PC al mismo
   router). Datos móviles apagados en el teléfono si la APK lo requiere.
3. En la APK, buscar PCs: debe aparecer «Restaurant Pro - <nombre>» en
   menos de 10 s. Elegirla e iniciar sesión con usuario y PIN como siempre.
   La línea «Este teléfono: …» de la APK debe empezar igual que la IP grande
   del panel.
4. Sin APK: desde otra PC/laptop de la red,
   `pip install zeroconf` y `python scripts/buscar_pc.py 10 --ping`
   (muestra nombre, IP, puerto, TXT y si el `ping` TCP responde). En Android
   también sirven apps de "Service Browser"/"Bonjour Browser".
5. **Puerto ocupado**: con otro programa usando 5510 (p. ej.
   `python -m http.server 5510`), abrir Restaurant Pro → aviso «… usa el
   5511 …»; la APK debe encontrarla igual (mDNS anuncia 5511).
6. **Segunda copia**: abrir otra vez el programa → «Restaurant Pro ya está
   abierto en esta PC» y se trae al frente la primera ventana.
7. **Detener el servidor**: la PC debe desaparecer de la lista (despedida).
8. **Cerrar el programa**: igual, desaparece.
9. **Cambio de red**: cambiar la PC de WiFi o desconectar/conectar el cable;
   en ≤ 5 s el panel debe mostrar la nueva IP (sin reiniciar).
10. **Conexión manual**: con la detección apagada, escribir IP y puerto en la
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
  + `netinfo`/`broadcast` (zeroconf trae módulos compilados que PyInstaller
  no detecta solo).
- CI compila además el **instalador** con Inno Setup y lo prueba en
  silencio: sin casilla no crea reglas; con casilla crea las cuatro y el
  programa las da por buenas; reinstalar no duplica; desinstalar las borra.
  El artefacto «RestaurantePro-Windows» trae el ZIP portable y
  `RestaurantePro-Setup.exe`.
- CI (`.github/workflows/build.yml`): después de compilar, ejecuta el EXE con
  `RESTPRO_SELFTEST_MDNS=<archivo>`; el EXE importa zeroconf/ifaddr, arma el
  `ServiceInfo` real y sale con código 0 (sin abrir ventanas ni tocar datos).
  Si falta algo, la compilación falla.

## 9. Qué se probó y qué falta

**Probado (automático):**

- `tests/test_red_real.py` (simulación de adaptadores de Windows):
  WiFi + WSL + Default Switch, Ethernet + WiFi por métrica, ruta principal
  hacia un adaptador virtual (se descarta igual), red real 172.20.x,
  Hyper-V puenteado con puerta de enlace, VPN/Tailscale/ZeroTier/Hamachi/
  Bluetooth/Npcap, APIPA, CGNAT, públicas, adaptador desconectado, sin red;
  prioridad de la IP verificada, cambio .35 → .60, IP virtual guardada que
  se borra al iniciar, descartados solo en el log; puertos 5510 ocupado →
  5511, 5510+5511 → 5512, error 10013, copia propia (con y sin PIN), todos
  ocupados, alterno no guardado, puerto manual; reinicio tras una conexión
  vuelve al mismo puerto; mDNS solo con IP reales y puerto real; JSON
  exacto del `ping` y «PIN incorrecto.».
- `tests/test_discovery.py`, `tests/test_broadcast.py`,
  `tests/test_firewall.py`: ciclo de vida de mDNS, zeroconf real por
  loopback, broadcast con sockets reales, lógica del firewall, comandos
  `netsh` exactos y el instalador (sus líneas `netsh` = las del programa).
- LAN simulada con espacios de red de Linux (versión anterior): mDNS y
  broadcast encuentran la PC; sin multicast solo el broadcast.
- **Windows real en CI** (runner de GitHub con administrador):
  `prueba_red_windows.py` (GetAdaptersAddresses real, IP elegidas y
  descartadas en las anotaciones, puertos 5510–5515 con sockets exclusivos
  reales, segunda copia, todos ocupados), `prueba_firewall_windows.py`
  (reglas `netsh` reales) y `prueba_instalador_windows.py` (instalar,
  reglas, reinstalar, desinstalar).

**Pendiente (requiere hardware real):**

- **APK real en teléfonos Android** encontrando la PC en menos de 10 s, con
  la red como Privada y como Pública.
- PC Windows real con WiFi/Ethernet, WSL/Hyper-V/VPN instalados y antivirus.
- El aviso UAC **interactivo** (en CI el runner ya es administrador y no hay
  escritorio para aceptarlo) y la casilla del instalador vista por una
  persona.
- Cambio de WiFi/cable y suspensión en Windows real.
- Varias PCs Windows reales en la misma red.
- Routers reales con aislamiento de clientes / filtrado de multicast.
