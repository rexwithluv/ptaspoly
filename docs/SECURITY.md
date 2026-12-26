# Seguridad

## Cuentas y sesiones

- **Registro abierto,** con un interruptor en Administración para cerrarlo. Cerrado, se entra con invitación o por la lista de espera. Contra las cuentas falsas:
  - 10 intentos por hora y 10 cuentas nuevas al día por IP sin invitación, y un tope de 200 cuentas al día en todo el servidor (`PTASPOLY_OPEN_REGISTRATIONS_PER_DAY`); con invitación se sigue entrando.
  - Un campo trampa que solo rellenan los bots.
  - Tres días para confirmar el correo. Después, `get_current_user` responde `403 email_unconfirmed` a todo, menos a lo que usa `get_account_user`: ver la cuenta, reenviar el enlace, corregir el correo, aceptar condiciones, descargar los datos y borrar la cuenta. Las cuentas de administración no se bloquean (si falla el correo, alguien tiene que poder entrar), y sin SMTP nadie.
  - Sin confirmar no se pueden enviar imágenes al chat, y no se manda ningún correo de partidas.
  - Un correo sin confirmar se corrige en el acto, y los enlaces enviados al anterior dejan de valer.
- **Invitaciones.** Los códigos tienen usos máximos y caducidad, y la consulta pública de un código tiene límite de intentos por IP.
- **Contraseñas** con argon2id (`argon2-cffi`, perfil RFC 9106). Se exige un mínimo de 10 caracteres y se rechazan las contraseñas comunes. Los parámetros se actualizan solos (*rehash*) al iniciar sesión. Para que no se pueda adivinar si un email tiene cuenta midiendo el tiempo de respuesta, el login siempre ejecuta una verificación argon2.
- **Sesiones en servidor.**
  - El navegador recibe un token aleatorio de 256 bits en la cookie `ptaspoly_session` (`HttpOnly; Secure; SameSite=Strict; Path=/api`). La base de datos solo guarda su sha256.
  - Duran 60 días desde el último uso.
  - Se rotan al cambiar o recuperar la contraseña.
  - Cada usuaria ve y puede cerrar sus sesiones desde el perfil.
- **Reautenticación** con la contraseña actual para cambiar la contraseña o el email y para borrar la cuenta.
- **Enlaces por email** (verificar, recuperar, cambiar correo): son de un solo uso, caducan (1 h para la recuperación, 7 días para confirmar el correo y 48 h para cambiarlo) y se guardan hasheados. «He olvidado mi contraseña» responde lo mismo exista o no la cuenta. Crear una cuenta sí dice si el correo ya tiene una: el límite por IP impide probar listas.
- **Límite de intentos** con ventana deslizante, guardado en la base de datos para que funcione igual con varias réplicas: login (por IP y por email), registro, recuperación, verificación, invitaciones, acciones de juego y prueba de push.
- **Registro de seguridad** (`security_events`): registro, inicios de sesión correctos y fallidos, cambios de credenciales y borrado de cuenta. Guarda la IP truncada (/24 en IPv4, /48 en IPv6) y se conserva 90 días.
- **Panel de administración:** solo para cuentas `is_admin`. Puede mirar cualquier partida como espectador, con la misma vista que alguien de fuera: sin acciones, sin pujas propias, sin intercambios y **sin el chat**, que solo ven quienes juegan. Pasar turno, terminar, archivar y desactivar cuentas piden confirmación y quedan en el registro de seguridad, con quién lo hizo y sobre qué (`detail`).

## Peticiones

- **CSRF.** La cookie es `SameSite=Strict`. Además, toda petición que modifica datos debe llevar la cabecera `X-Requested-With: ptaspoly` (un formulario de otro sitio no puede añadirla) y, si el navegador envía `Origin`, tiene que ser el de la app. También se rechaza `Sec-Fetch-Site: cross-site`.
- **Validación.** Todo lo que entra pasa por esquemas Pydantic con longitudes máximas. El servidor es autoritativo: los dados, los precios y las reglas solo existen en el servidor.
- **Cabeceras:**
  - API: `Content-Security-Policy: default-src 'none'`, `Cache-Control: no-store`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`.
  - Web: una CSP estricta con hashes, generada por SvelteKit en el `index.html` (sin scripts inline sin hash ni orígenes de terceros), más `frame-ancestors 'none'` desde nginx.
- **El orden de los mazos es secreto.** La API nunca lo envía al cliente.
- **Pujas selladas.** Los importes de las demás no se envían nunca antes del cierre; solo quién ha respondido.
- **Intercambios.** Solo los ven las dos implicadas. El motor los revalida al aceptarlos y tienen límite de ritmo (ofertas por hora y pendientes por jugadora).
- **SSRF.** Las suscripciones push solo se aceptan si apuntan a los servicios oficiales: FCM, Mozilla, Apple y WNS.
- **XSS.** Svelte escapa todo por defecto. El único `{@html}` es el Markdown legal, que viene de ficheros propios y además pasa por DOMPurify.

## Origen propio (desde la v2.0)

La app está en su propio subdominio, `ptaspoly.rexwithluv.dev`: su **origen** no lo comparte con ninguna otra web. Hasta la v1.x estaba en `rexwithluv.dev/casina`, el mismo origen que el resto del dominio, y un XSS en cualquier otra app podría haber hecho peticiones con la sesión de la usuaria. Ahora:

- las cookies, el almacenamiento local y el service worker son solo de PtasPoly;
- la cookie es `HttpOnly` y está limitada a `Path=/api`;
- no se guarda nada sensible en `localStorage`, solo el idioma, los ajustes de apariencia y si ya viste la bienvenida;
- las acciones críticas piden la contraseña;
- la CSP es estricta.

## Infraestructura

- **Contenedores** sin root, con sistema de ficheros de solo lectura (salvo `/tmp`, montado como `emptyDir`), sin capabilities, con `seccomp: RuntimeDefault` y sin token de ServiceAccount.
- **NetworkPolicies:** todo el tráfico entrante está denegado por defecto. Solo Traefik llega a backend y frontend, y solo backend y worker llegan a MariaDB.
- **Secretos** en un `Secret` de Kubernetes creado a mano, nunca en el repo.
- **CI:** Dependabot, `pip-audit` y `npm audit`, y Trivy sobre las imágenes.
- `uvicorn --forwarded-allow-ips '*'` confía en `X-Forwarded-For`. Es aceptable porque las NetworkPolicies hacen que solo Traefik pueda hablar con el backend.

## Pendiente o posible mejora

- 2FA (TOTP), en la fase 2.
- Alertas por email ante inicios de sesión desde un dispositivo nuevo.
- Cifrado de las copias de seguridad que se quedan en el servidor. Las de fuera van cifradas con restic (`docs/DEPLOY.md`, sección 6).
