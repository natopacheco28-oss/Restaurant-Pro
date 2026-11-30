# Seguridad del protocolo PC ⇄ APK — riesgos y propuestas

Este documento describe **honestamente** el nivel de protección actual del
servidor de comandas (TCP, puerto 5510) y propone mejoras para una versión
futura. Ninguna de las propuestas se aplicó de forma unilateral porque
romperían la compatibilidad con la APK Restaurant Pro Móvil 1.1.

## 1. Situación actual

| Elemento | Cómo funciona | Nivel real |
|----------|---------------|------------|
| Transporte | TCP en texto plano (JSON por línea), sin TLS | **Sin cifrado**: cualquiera en la misma red WiFi puede leer y modificar el tráfico |
| Token de conexión | Valor fijo opcional, configurado en Ajustes → Cocina / Red; viaja en cada petición | Evita conexiones accidentales; **no** protege contra alguien que capture el tráfico |
| PIN de usuarios (4–6 dígitos) | Hash SHA-256 + sal en la BD; viaja en claro en `login` | Débil (espacio pequeño, sin cifrado en tránsito) |
| PIN de desarrollador (`reset_user_data`) | Verificado contra el hash PBKDF2 del usuario maestro; bloqueo de 60 s tras 5 fallos por IP | **Está integrado en la APK y puede extraerse** con herramientas de ingeniería inversa. Es una confirmación contra errores, **no** una protección fuerte |
| Detección automática (mDNS) | La PC anuncia `_restaurantpro._tcp` con nombre, IP, puerto y TXT `app=restaurant-pro`, `protocol=2` (sin PIN, token, usuarios ni datos del negocio) | **No autentica**: cualquier equipo de la red puede anunciar un servicio con el mismo tipo y nombre. Solo ayuda a encontrar la PC; el login no cambia. Ver [`DESCUBRIMIENTO_MDNS.md`](DESCUBRIMIENTO_MDNS.md) |
| `user_id` | Lo declara la APK tras el login | El servidor no puede distinguir una APK legítima de otra que envíe el mismo `user_id` |

Consecuencias prácticas:
- Una persona dentro de la red local que conozca el protocolo podría enviar
  comandas a nombre de otro mesero o restablecer los datos de un usuario.
- El daño de `reset_user_data` está **acotado por diseño**: solo borra
  comandas cuyo propietario es ese usuario, nunca la cuenta, el catálogo,
  las mesas, los clientes ni las ventas, y cada operación previa queda en
  los respaldos automáticos de la PC.

## 2. Mitigaciones recomendadas hoy (sin cambiar la APK)

1. Usar una **red WiFi exclusiva** para los dispositivos del restaurante
   (no la de clientes), con WPA2/WPA3 y contraseña fuerte.
2. Configurar un **token de conexión** largo en Ajustes → Cocina / Red.
3. Bloquear el puerto 5510 en el firewall de Windows para todo lo que no sea
   la red local del restaurante.
4. Mantener activados los **respaldos automáticos** de la PC.

## 3. Propuestas para una actualización coordinada PC + APK

1. **TLS con certificado autofirmado y *pinning***: la PC genera su par de
   claves en el primer arranque y muestra la huella (o un código QR) en
   Ajustes; la APK la guarda al emparejarse y rechaza cualquier otro
   certificado. Mantener el puerto actual en texto plano un tiempo para
   APKs antiguas, con opción para desactivarlo.
2. **Emparejamiento de dispositivos**: en lugar de un token compartido,
   cada APK se empareja escaneando un QR de un solo uso y recibe una clave
   propia (revocable desde la PC).
3. **Sesiones con token por usuario**: `login` devuelve un token aleatorio
   de sesión (con expiración) que sustituye al `user_id` declarado; el
   servidor deriva la identidad del token, no de lo que diga la petición.
4. **Firmar peticiones** (HMAC-SHA256 con la clave del dispositivo, nonce y
   marca de tiempo) para evitar repeticiones y manipulación si no se adopta TLS.
5. **Retirar el PIN de desarrollador de la APK**: que `reset_user_data` lo
   autorice la PC (confirmación en pantalla de la PC o clave del negocio
   introducida por el administrador), no un secreto embebido en la app.
6. **PINs de usuario más largos** (6 dígitos mínimo) y bloqueo por intentos
   en `login`, igual que en `reset_user_data`.
