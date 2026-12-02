# Seguridad

## Cuentas y sesiones

- **Registro solo por invitación.** Los códigos tienen usos máximos y caducidad, y la consulta pública de un código tiene límite de intentos por IP.
- **Contraseñas** con argon2id (`argon2-cffi`, perfil RFC 9106). Se exige un mínimo de 10 caracteres y se rechazan las contraseñas comunes. Los parámetros se actualizan solos (*rehash*) al iniciar sesión. Para que no se pueda adivinar si un email tiene cuenta midiendo el tiempo de respuesta, el login siempre ejecuta una verificación argon2.
- **Sesiones en servidor.**
  - El navegador recibe un token aleatorio de 256 bits en la cookie `casina_session` (`HttpOnly; Secure; SameSite=Strict; Path=/casina/api`). La base de datos solo guarda su sha256.
  - Duran 60 días desde el último uso.
  - Se rotan al cambiar o recuperar la contraseña.
  - Cada usuaria ve y puede cerrar sus sesiones desde el perfil.
- **Reautenticación** con la contraseña actual para cambiar la contraseña o el email y para borrar la cuenta.
- **Enlaces por email** (verificar, recuperar, cambiar correo): son de un solo uso, caducan (1 h para la recuperación y 48 h para el resto) y se guardan hasheados. «He olvidado mi contraseña» responde lo mismo exista o no la cuenta.
- **Límite de intentos** con ventana deslizante, guardado en la base de datos para que funcione igual con varias réplicas: login (por IP y por email), registro, recuperación, verificación, invitaciones, acciones de juego y prueba de push.
- **Registro de seguridad** (`security_events`): registro, inicios de sesión correctos y fallidos, cambios de credenciales y borrado de cuenta. Guarda la IP truncada (/24 en IPv4, /48 en IPv6) y se conserva 90 días.

## Peticiones

- **CSRF.** La cookie es `SameSite=Strict`. Además, toda petición que modifica datos debe llevar la cabecera `X-Requested-With: casina` (un formulario de otro sitio no puede añadirla) y, si el navegador envía `Origin`, tiene que ser el de la app. También se rechaza `Sec-Fetch-Site: cross-site`.
- **Validación.** Todo lo que entra pasa por esquemas Pydantic con longitudes máximas. El servidor es autoritativo: los dados, los precios y las reglas solo existen en el servidor.
- **Cabeceras:**
  - API: `Content-Security-Policy: default-src 'none'`, `Cache-Control: no-store`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`.
  - Web: una CSP estricta con hashes, generada por SvelteKit en el `index.html` (sin scripts inline sin hash ni orígenes de terceros), más `frame-ancestors 'none'` desde nginx.
- **El orden de los mazos es secreto.** La API nunca lo envía al cliente.
- **Pujas selladas.** Los importes de las demás no se envían nunca antes del cierre; solo quién ha respondido.
- **Intercambios.** Solo los ven las dos implicadas. El motor los revalida al aceptarlos y tienen límite de ritmo (ofertas por hora y pendientes por jugadora).
- **SSRF.** Las suscripciones push solo se aceptan si apuntan a los servicios oficiales: FCM, Mozilla, Apple y WNS.
- **XSS.** Svelte escapa todo por defecto. El único `{@html}` es el Markdown legal, que viene de ficheros propios y además pasa por DOMPurify.

## Riesgo aceptado: subruta compartida

La app está en `rexwithluv.dev/casina`, el **mismo origen** que las demás apps del dominio. Un XSS en cualquiera de ellas podría hacer peticiones a `/casina/api` con la sesión de la usuaria. Cómo lo mitigamos:

- la cookie es `HttpOnly`, así que no se puede leer desde JavaScript, y está limitada a `Path=/casina/api`;
- no se guarda nada sensible en `localStorage`, solo el idioma y si ya viste la bienvenida;
- las acciones críticas piden la contraseña;
- la CSP de Casiña es estricta.

**Si en algún momento te preocupa más:** sirve la app en un subdominio (por ejemplo `casina.rexwithluv.dev`). Basta con cambiar `PTASPOLY_PUBLIC_URL`, `BASE_PATH` del frontend, el Ingress y las rutas del manifest.

## Infraestructura

- **Contenedores** sin root, con sistema de ficheros de solo lectura (salvo `/tmp`, montado como `emptyDir`), sin capabilities, con `seccomp: RuntimeDefault` y sin token de ServiceAccount.
- **NetworkPolicies:** todo el tráfico entrante está denegado por defecto. Solo Traefik llega a backend y frontend, y solo backend y worker llegan a MariaDB.
- **Secretos** en un `Secret` de Kubernetes creado a mano, nunca en el repo.
- **CI:** Dependabot, `pip-audit` y `npm audit`, y Trivy sobre las imágenes.
- `uvicorn --forwarded-allow-ips '*'` confía en `X-Forwarded-For`. Es aceptable porque las NetworkPolicies hacen que solo Traefik pueda hablar con el backend.

## Pendiente o posible mejora

- 2FA (TOTP), en la fase 2.
- Alertas por email ante inicios de sesión desde un dispositivo nuevo.
- Cifrado de las copias de seguridad.
