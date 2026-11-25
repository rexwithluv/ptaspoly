# Diseño

## 1. Arquitectura

```
 Navegador / PWA ─https─► Traefik ─/casina/api─► backend (FastAPI) ─┐
                               └──/casina─────► frontend (nginx, SPA) │
                                                                      ▼
 Apple / Google / Mozilla push ◄── worker (misma imagen) ◄──────► MariaDB
                     (y SMTP)        · turnos caducados
                                     · recordatorios
                                     · outbox de avisos
                                     · purgas RGPD
```

- **Servidor autoritativo.** Los dados se tiran en el servidor con `secrets.SystemRandom`, y el cliente solo envía intenciones («tirar», «comprar»…). El resultado de cada tirada queda guardado en un evento.
- **Motor puro** (`casina_engine`). La función `apply_action(board, state, action, dice)` devuelve un estado nuevo y una lista de eventos, sin efectos secundarios. Un test impide que el motor importe FastAPI o SQLAlchemy. Una simulación con bots aleatorios juega 120 partidas completas y comprueba invariantes en cada paso.
- **Mismo origen.** La SPA y la API comparten `rexwithluv.dev/casina`, así que no hace falta CORS y la cookie es de primera parte. Los riesgos de compartir dominio están en [SECURITY.md](SECURITY.md).

## 2. Turnos asíncronos: cómo se evitan los bloqueos

Regla de oro: **solo se espera a una persona, la jugadora activa, y siempre con un plazo.**

```
AWAITING_ROLL ──roll──► [mover + resolver casilla automáticamente] ──► AWAITING_BUY ─buy/decline─┐
   ▲     ▲                                                          └──────────────────────────► MANAGE ─end_turn─► siguiente
   │     └──────── dobles (tira otra vez) ◄──────────────────────────────────────────────────────┘
IN_JAIL (Cruising): pagar taxi / usar carta → AWAITING_ROLL; tirar: dobles → sale y mueve;
                    3.er fallo → paga y mueve; si no → MANAGE
```

- **Todo lo que no es decisión de la jugadora activa se resuelve solo:**
  - alquileres, impuestos y cartas, incluidas las de «cada jugadora te paga»;
  - ir a Cruising;
  - deudas: si no llega el dinero, el motor liquida de forma determinista. Primero hipoteca lo que no tiene edificios, empezando por lo más barato. Después vende edificios de uno en uno, manteniendo el grupo parejo. Si aun así no llega, bancarrota: los bienes pasan a la acreedora, o a la banca si la deuda era con ella.
- **Sin subastas ni intercambios en el MVP.** Si alguien no compra, la casilla queda libre.
- **Plazo por turno** (`turn_deadline`, configurable al crear la partida; 24 h por defecto). Cuando vence, el worker aplica la acción `timeout`, una política prudente:
  - tira los dados (en Cruising, intenta sacar dobles);
  - **no compra**;
  - termina el turno.

  Los eventos quedan marcados como `auto`.
- **Jugadoras dormidas.** Tras N turnos caducados seguidos (2 por defecto) su plazo baja a 1 h, para que una ausente no frene a las demás. Cualquier acción suya la despierta.
- **Recordatorio** al 75 % del plazo.
- **Límite de rondas opcional.** Al llegar, gana quien tenga más patrimonio, para que la partida no se alargue meses.

### Concurrencia

Cada acción es una transacción:

1. `SELECT … FOR UPDATE` de la fila de la partida.
2. Comprobar que actúa la jugadora activa, que la fase admite la acción y que `expected_version` coincide con la versión actual.
3. Ejecutar el motor.
4. Guardar el `state` nuevo y hacer `version + 1`.
5. Añadir los eventos.
6. Encolar los avisos.
7. `COMMIT`.

Una versión obsoleta devuelve **409**. Así un doble toque, o una carrera con el worker, nunca aplica una acción dos veces. El worker usa `FOR UPDATE SKIP LOCKED` para no esperar a una jugadora que está jugando en ese momento.

## 3. Tiempo real: polling

Con la partida abierta, el navegador consulta `GET /games/{id}/state?since=<version>` cada 4 s, y solo si la pestaña está visible. Si no hay cambios, la respuesta es un `304` vacío. Con la partida cerrada, el aviso llega por push o email.

- **Por qué no SSE:** obligaría a endpoints async con conexiones abiertas y a coordinar varias réplicas, e iOS corta esas conexiones en segundo plano. La ganancia serían unos 2 s en un juego que se juega por turnos.
- **Por qué no WebSockets:** no hay tráfico intenso del cliente al servidor que lo justifique.

Si algún día interesa, `?since=` permite pasar a SSE sin tocar el modelo.

## 4. Notificaciones

- **Outbox transaccional** (tabla `notifications`): el aviso se guarda **en la misma transacción** que el cambio de partida. Así nunca se pierde un «te toca», ni se envía uno por un cambio que luego falló. Tras el commit se intenta una entrega inmediata. El worker es la red de seguridad: revisa la tabla cada ~5 s, reintenta con backoff exponencial (hasta 6 intentos) y deduplica con `dedup_key`.
- **Interfaz `Notifier`** (`notifications/base.py`), con `send(recipient, message) -> ok | retry | permanent_failure`. Hay dos implementaciones:
  - `WebPushNotifier`: Web Push con VAPID y payload cifrado. Si el servicio responde 404 o 410, borra la suscripción caducada.
  - `EmailNotifier`: SMTP.

  Añadir otro canal consiste en escribir otra clase.
- **Enrutado:**
  1. Push a todos los dispositivos de la usuaria.
  2. Si ninguno lo acepta (no hay suscripción o caducó), email. Solo si el correo está verificado y la usuaria lo tiene activado para ese tipo de aviso.
- **VAPID:** es un par de claves P-256 que generas una vez (`scripts/generate_vapid_keys.py`).
  - El navegador recibe la clave pública al suscribirse.
  - El servidor firma cada envío con la privada.
  - Los servicios de push (Apple, Google, Mozilla) solo aceptan mensajes firmados con esa clave y no pueden leer el contenido, que va cifrado.
  - Si cambias la clave privada, todas las suscripciones dejan de valer.
- **SSRF:** solo se aceptan endpoints de push de servicios conocidos (`routers/push.py`), porque el servidor hace POST a esas URLs.
- **PWA e iOS:**
  - En iOS (16.4 o posterior) el push solo existe si la web se añade a la pantalla de inicio. El permiso se pide al pulsar un botón. Si no se instala, los avisos llegan por email.
  - En escritorio y Android el push funciona sin instalar nada.

## 5. Modelo de datos

| Tabla | Para qué |
|---|---|
| `users` | Cuenta: email, hash argon2id, nombre visible, ficha, color e idioma |
| `sessions` | Sesiones en servidor. Se guarda el sha256 del token, nunca el token |
| `invitations`, `invitation_uses` | Registro solo con invitación (usos máximos y caducidad; opcionalmente ligada a una partida) |
| `email_tokens` | Enlaces de un solo uso: verificar correo, recuperar contraseña, cambiar correo |
| `legal_acceptances` | Qué versión de los términos y la privacidad aceptó cada usuaria y cuándo |
| `notification_preferences` | Canal (push o email) por tipo de aviso |
| `push_subscriptions` | Dispositivos suscritos a Web Push |
| `games` | Estado de la partida: snapshot JSON del motor, `version`, columnas desnormalizadas (`status`, `current_participant_id`, `turn_deadline`, `reminder_at`) y copia del tablero |
| `game_participants` | Plaza de cada jugadora. `user_id` pasa a NULL si borra la cuenta |
| `game_events` | Historial de la partida. Solo se añaden filas; los eventos guardan datos y el texto lo genera el cliente en su idioma |
| `notifications` | Outbox de avisos |
| `security_events`, `rate_limit_hits` | Auditoría de seguridad y límite de intentos |

Fase 2: `trade_offers`, `auctions`, `auction_bids` y `totp_secrets`. Encajan sin cambiar lo existente.

## 6. Idiomas

- **Interfaz** (`frontend/src/lib/i18n/{es,gl}.ts`): diccionarios tipados. Si a una clave le falta la traducción en gallego, el compilador da error.
- **Historial:** se guarda como datos (`kind` + `data`), así que cada persona lo lee en su idioma.
- **Push y emails:** `backend/src/casina_api/i18n/{es,gl}.json`, en el idioma de la destinataria.
- **Tablero y cartas:** cada texto lleva `{es, gl}` dentro del YAML.

## 7. Estructura

```
backend/src/casina_engine   motor puro (board, state, actions, engine, rent, building, dice, config_loader)
backend/src/casina_api      API, modelos, seguridad, notificaciones, worker, CLI
backend/alembic             migraciones
backend/tests               engine/ (reglas + simulación) y api/
config/                     tablero, cartas y textos legales (editables)
frontend/                   SvelteKit SPA, service worker, nginx.conf
deploy/k8s + kustomization.yaml   manifiestos de producción
deploy/dev/proxy.conf       proxy local que imita las rutas de Traefik
e2e/smoke.mjs               prueba de extremo a extremo con Playwright
```
