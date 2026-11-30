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
  real**, porque los teléfonos no los alcanzan.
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

## 5. Firewall de Windows

Se necesita permitir, en redes **Privadas**:

| Tráfico | Para qué |
|---------|----------|
| **UDP 5353** entrante, multicast **224.0.0.251** | mDNS (anuncio y respuestas) |
| **TCP 5510** entrante (o el puerto configurado) | Comandas de la APK |

### Configuración asistida (con permiso del usuario)

El programa **nunca cambia el firewall en silencio**:

1. ~4 s después de abrir (solo Windows, con el servidor de comandas activo)
   revisa las reglas **sin permisos de administrador**. Si falta algo,
   muestra la ventana **«Permitir la conexión de la APK»** con lo que hará.
2. Solo si pulsas **Permitir**, Windows muestra su aviso de administrador
   (UAC). Si lo rechazas, no se cambia nada.
3. Se crean, en el grupo «Restaurant Pro», limitadas a **este programa** y a
   los perfiles **Privado y Dominio** (nunca Público):
   - «Restaurant Pro - comandas (TCP <puerto>)»
   - «Restaurant Pro - deteccion mDNS (UDP 5353)»
4. Si Windows guardó reglas de **bloqueo** para este programa (por pulsar
   «Cancelar» en su aviso la primera vez), se **desactivan** (no se borran),
   porque un bloqueo gana a cualquier permiso.
5. Si la red de la PC está como **Pública**, la ventana ofrece (casilla)
   marcarla como **Privada**; sin esa casilla no se toca.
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
New-NetFirewallRule -DisplayName "Restaurant Pro - comandas (TCP 5510)" -Group "Restaurant Pro" -Direction Inbound -Protocol TCP -LocalPort 5510 -Profile Private,Domain -Action Allow
New-NetFirewallRule -DisplayName "Restaurant Pro - deteccion mDNS (UDP 5353)" -Group "Restaurant Pro" -Direction Inbound -Protocol UDP -LocalPort 5353 -Profile Private,Domain -Action Allow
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
  bloqueo, red Pública, script sin perfil Público, comillas en rutas, UAC
  cancelado, error del script, aviso al iniciar solo cuando falta algo,
  «No volver a preguntar».
- Firewall REAL de Windows en CI (runner con administrador): ver
  `scripts/prueba_firewall_windows.py`.

**Pendiente (requiere hardware real):**

- APK real en un teléfono Android encontrando la PC.
- EXE en Windows con red WiFi/Ethernet real y antivirus; el aviso UAC
  interactivo (en CI no hay escritorio para aceptarlo).
- Varias PCs Windows reales en la misma red.
- Cambio de WiFi/cable en Windows real.
- Routers con aislamiento de clientes / filtrado de multicast.
