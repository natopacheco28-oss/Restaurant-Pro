# Conexión de la APK con la PC (IP y puerto escritos a mano)

Desde la versión 1.15.0 **no hay detección automática**: la PC no se anuncia
en la red (se quitaron mDNS/DNS-SD y la búsqueda por broadcast UDP). La PC
muestra su IP y su puerto; el mesero los escribe una vez en la APK y la APK
los guarda.

> Código: `app/core/network/netinfo.py` (IP de la PC) ·
> `app/core/network/comanda_server.py` (servidor TCP y puertos) ·
> `app/core/network/firewall.py` (reglas de Windows) · panel:
> `app/qml/pages/PhoneConnectionPanel.qml` · pruebas:
> `tests/test_red_manual.py`, `tests/test_firewall.py`,
> `scripts/prueba_red_windows.py`.

## 1. Paso a paso

1. En la PC: **Configuración → Cocina / Red → Conexión con el teléfono**.
   Arriba dice «Escribe estos datos en la APK (conexión manual):» con la
   **IP** (por ejemplo `192.168.1.35`) y el **Puerto** (normalmente `5510`)
   en letra grande. Se pueden seleccionar y copiar.
2. En el teléfono (conectado al **mismo WiFi** del restaurante): en la APK,
   conexión manual → escribir la IP y el puerto → conectar. La APK hace
   `ping` y, si responde Restaurant Pro, pide usuario y PIN como siempre.
3. Listo: la APK recuerda IP y puerto. Solo hay que volver a escribirlos si
   la IP de la PC cambia (otro módem, otro WiFi, el módem la reasignó).
   Para que no cambie, se puede reservar la IP de la PC en el módem (DHCP
   reservado / IP fija).

## 2. Cómo detecta la PC su IP

Funciona en cualquier PC donde se instale, sin depender del nombre de la
tarjeta de red:

1. **Ruta del sistema**: se «conecta» un socket UDP hacia 8.8.8.8 / 1.1.1.1
   (no envía ningún paquete) y se lee la dirección local que eligió Windows.
   Sin internet se prueba con direcciones típicas de módem (192.168.1.1,
   192.168.0.1, 10.0.0.1, 172.16.0.1). Es la IP que normalmente ve el
   teléfono.
2. **Lista de adaptadores** (GetAdaptersAddresses en Windows; ifaddr en
   Linux/macOS; respaldo: IP del nombre del equipo) para saber si es Wi-Fi o
   Ethernet y mostrar las demás IP.

Orden en el panel: la IP de la ruta (si no es de una VPN/adaptador virtual),
luego las que tienen puerta de enlace, privadas, por métrica. Los adaptadores
virtuales (vEthernet WSL/Default Switch, VirtualBox, VMware, VPN…) y las
169.254.x van **al final**. Un vEthernet de Hyper-V con la puerta de enlace
(switch externo, es la red real puenteada) se trata como Ethernet normal.
No se desactiva ni modifica ningún adaptador.

**Nunca queda vacío** si la PC tiene alguna IPv4 aparte de 127.x. Si la
mejor disponible es dudosa se muestra igual con un aviso:

| Caso | Aviso en el panel |
|------|-------------------|
| 169.254.x | «El módem no le dio dirección a esta PC (169.254…). Desconecta y vuelve a conectar el cable o reinicia el módem.» |
| Adaptador virtual / VPN | «Esta dirección parece de un adaptador virtual o VPN. Si el teléfono no conecta, prueba con las otras direcciones o revisa el cable/WiFi.» |
| IP pública | «Esta dirección no es de red local: el cable puede ir a un módem en modo puente distinto del que da el WiFi al teléfono.» |

Si cambia la IP, el panel se actualiza solo (lectura con caché de 4 s), sin
reiniciar el servidor. El log del programa registra cada cambio:
`Red: IP de esta PC <ip> (<adaptador>) …` con todas las IP leídas.

## 3. Puerto

- **5510** por defecto (Configuración → Cocina / Red).
- Si otro programa lo ocupa se usa el siguiente libre **5511–5515** (nunca
  uno aleatorio, sin guardarlo) y el panel avisa:
  «El puerto 5510 está ocupado por otro programa. Restaurant Pro usa el
  5511: en la APK escribe 5511 como puerto.»
- Si Restaurant Pro ya está abierto en la PC, no se abre un segundo servidor
  y se trae la ventana existente al frente.

## 4. Firewall de Windows

Reglas (solo desde la red local, perfiles Privado y Público):

| Regla | Qué permite |
|-------|-------------|
| «Restaurant Pro» | El programa `RestaurantePro.exe` |
| «Restaurant Pro TCP» | TCP 5510-5515 |
| «Restaurant Pro TCP <n>» | Solo si se eligió un puerto fuera de 5510–5515 |

Las crea el instalador (casilla marcada por defecto) o el programa al
iniciar si faltan (confirmación + aviso UAC). El firewall **nunca** se
desactiva. Las reglas UDP «Restaurant Pro mDNS» y «Restaurant Pro broadcast»
de versiones anteriores se **borran** al instalar y al configurar el
firewall.

## 5. Si el teléfono no conecta

1. ¿El teléfono está en el **mismo WiFi** que la PC? Las tres primeras
   partes de la IP deben coincidir: en la APK, la línea «Este teléfono: …»
   debe empezar igual que la IP de la PC (el panel lo recuerda).
2. ¿El puerto escrito es el del panel (5510 o el alterno avisado)?
3. ¿Semáforo del servidor en verde y firewall «listo»? Si no, «Configurar
   firewall…» y, si la red es Pública, «Marcar como Privada…».
4. Si hay varias IP en «Otras direcciones de esta PC», probar con ellas.
5. Redes de invitados / «aislamiento de clientes» del módem impiden que el
   teléfono vea la PC: usar la red principal.

## 6. Pruebas

- **Automáticas (Linux, simulando las redes de Windows)**:
  `tests/test_red_manual.py` — Wi-Fi + WSL + Default Switch, IP de la ruta
  ausente de la lista de adaptadores, Ethernet + Wi-Fi, red 172.x real,
  Hyper-V externo, VPN, APIPA, solo virtuales, IP pública, cambio de IP,
  respaldo por nombre del equipo, puertos 5510→5511…5515, segunda copia,
  ping exacto por TCP real. `tests/test_firewall.py` — reglas netsh.
- **CI de Windows real**: el EXE empaquetado muestra su IP y responde `ping`
  (`RESTPRO_SELFTEST_RED=<archivo>`); `scripts/prueba_red_windows.py` lee
  los adaptadores reales y prueba los puertos con sockets reales;
  `scripts/prueba_firewall_windows.py` y `scripts/prueba_instalador_windows.py`
  prueban las reglas (y que se borran las UDP antiguas).
- **Pendiente**: conexión con un teléfono real en la red del restaurante.
