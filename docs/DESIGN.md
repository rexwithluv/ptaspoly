# Diseño

## 1. Arquitectura

```
 Navegador / PWA ─https─► Traefik ─/api─► backend (FastAPI) ───┐
            (ptaspoly.rexwithluv.dev)  └──/───► frontend (nginx, SPA) │
                                                                      ▼
 Apple / Google / Mozilla push ◄── worker (misma imagen) ◄──────► MariaDB
                     (y SMTP)        · turnos caducados
                                     · recordatorios
                                     · outbox de avisos
                                     · purgas RGPD
```

- **Servidor autoritativo.** Los dados se tiran en el servidor con `secrets.SystemRandom`, y el cliente solo envía intenciones («tirar», «comprar»…). El resultado de cada tirada queda guardado en un evento.
- **Motor puro** (`ptaspoly_engine`). La función `apply_action(board, state, action, dice)` devuelve un estado nuevo y una lista de eventos, sin efectos secundarios. Un test impide que el motor importe FastAPI o SQLAlchemy. Una simulación con bots aleatorios juega 120 partidas completas y comprueba invariantes en cada paso.
- **Origen propio.** La SPA y la API comparten `ptaspoly.rexwithluv.dev` (la API en `/api`), así que no hace falta CORS y la cookie es de primera parte. Desde la v2.0 la app tiene subdominio propio y no comparte origen con ninguna otra web ([SECURITY.md](SECURITY.md)).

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

## 2 bis. Fase 2: intercambios, subastas, deudas y gestión fuera de turno

Todo sigue la regla de oro: **nada espera a nadie** salvo, con plazo, a la jugadora activa.

- **Subastas selladas.** Si la jugadora activa no compra una calle (o no le llega), el motor abre una subasta y su turno sigue sin pararse.
  - **Las pujas no pasan por el motor ni tocan la fila de la partida** (tabla `auction_bids`), así que pujar no cambia la `version` y nunca provoca un 409 a quien está jugando.
  - Cada jugadora puja o pasa, y puede cambiar su puja hasta el cierre. Nadie ve los importes de las demás; solo quién ha respondido.
  - El cierre llega al vencer el plazo (lo hace el worker) o en cuanto han respondido todas. Entonces el motor recibe las pujas (`resolve_auction`): gana la más alta que se pueda pagar en ese momento y, si hay empate, la primera en llegar. Las pujas se revelan en el historial.
- **Intercambios como ofertas pendientes** (tabla `trade_offers`).
  - Se pueden proponer en cualquier momento. La otra jugadora acepta, rechaza o contraoferta cuando entra, y las ofertas caducan a las 48 h.
  - Al aceptar, el motor **revalida todo** (`execute_trade`): propiedad, grupos sin edificios, dinero, cartas e interés de las hipotecas. Si algo ya no cuadra, la oferta pasa a `invalid` y no se aplica nada.
  - Las ofertas pendientes solo las ven las dos implicadas; el intercambio hecho aparece en el historial de todas.
- **Deudas manuales.** Si la jugadora activa debe más de lo que tiene, pero podría reunirlo, la partida pasa a `RAISING_FUNDS`.
  - Ella elige qué vender o hipotecar y paga, con un plazo corto (`debt_minutes`, 2 h por defecto).
  - Si no decide a tiempo, o pulsa «Que lo haga el banco», se aplica la liquidación automática.
  - Las deudas que surgen fuera de turno (por ejemplo, cartas de «cada jugadora te paga») siguen resolviéndose solas.
- **Gestión fuera de turno.** Cualquiera puede construir, vender, hipotecar o deshipotecar cuando quiera, como en las reglas clásicas. El motor calcula `square_actions` para que la interfaz solo ofrezca lo que va a funcionar.
  - Edificar en todo el grupo (`BUILD_GROUP`) es una sola acción, todo o nada: sube un nivel las calles que van por detrás. No cambia ninguna regla, da lo mismo que ir calle por calle. `group_builds` dice qué calles, cuánto cuesta y, si no se puede, por qué.
- **Interés de hipoteca al recibir una propiedad hipotecada** (por intercambio o bancarrota): el 10 %, como en las reglas clásicas.
- **Vacaciones y horas de silencio.**
  - De vacaciones, tus turnos tienen un plazo de 10 minutos y no recibes avisos de juego.
  - Durante las horas de silencio, los avisos esperan a que acaben (en tu zona horaria). Los plazos de los turnos siguen corriendo.
- **Novedades.** Cada plaza guarda `last_seen_seq`. Al volver a una partida ves «Mientras no estabas», un resumen personalizado. La lista de partidas muestra las novedades, las subastas abiertas y las ofertas recibidas.

## 3. Tiempo real: polling

Con la partida abierta, el navegador consulta `GET /games/{id}/state?since=<activity>` cada 4 s, y solo si la pestaña está visible. `activity` es un contador que sube con cualquier cambio visible (estado, ofertas, pujas). La `version` del motor solo cambia con las jugadas. Si no hay cambios, la respuesta es un `304` vacío. Con la partida cerrada, el aviso llega por push o email.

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

### «El juego sigue aquí»
Dos avisos para quien se ha ido alejando (`services/comeback.py`); el worker los busca cada media hora.

- `come_back`: sin partidas a los 14, 45 y 90 días de acabar la última (o de crear la cuenta), si no ha abierto la app en los dos últimos días.
- `autopilot_reminder`: a los 7, 21 y 45 días de tener una partida en automático.
- Solo el último de cada uno puede ir por correo, si no llega a ningún dispositivo.
- Después del tercero, silencio. Volver a jugar pone la cuenta a cero.
- Como mucho uno de los dos por semana, entre las 11 y las 21 h de su zona horaria. Ninguno en vacaciones.
- Al enviarlo se comprueba otra vez: si ya ha vuelto, no sale.

### Partidas en pausa
La administración puede parar una partida en marcha (`services/pause.py`, `games.paused_at`), casi siempre porque todo el mundo está en automático.

- El worker no la toca: ni turnos, ni subastas, ni perdones, ni tratos, ni recordatorios. Tampoco cuenta como atascada.
- Vuelve a andar cuando alguien de la partida toca «Seguir jugando» (o quita el automático); esa persona pasa a jugar sus turnos. También puede reanudarla la administración.
- Al volver, todos los plazos se corren lo que duró la pausa.
- Avisos `game_paused` (a quien sigue en la partida, también en automático) y `game_resumed` (a las demás personas).

### Avisos a la administración
Solicitudes de acceso, denuncias y mensajes del buzón avisan a cada cuenta de administración **al momento, al móvil y también al correo**. Son dos filas de `notifications`, una por canal: si falla el correo, solo se repite el correo.

- Lo que llega en los 15 minutos siguientes a un aviso va junto en el próximo (`ADMIN_EVERY`). El total se cuenta al enviarlo; si ya no queda nada pendiente, no se envía.
- El aviso dice cuántos hay. Nunca lleva el texto ni el nombre de quien escribe.
- Respetan las horas de silencio.
- El menú enseña cuánto queda por atender (`admin_waiting`). Baja al contestar, archivar o resolver, no al mirarlo.

### Por qué el buzón no crea issues en GitHub
Se llegó a programar ([PR 415](https://github.com/rexwithluv/ptaspoly/pull/415), sin fusionar): cada mensaje creaba una issue en un repositorio privado aparte. Se descartó tras buscar si era una práctica habitual.

- Existe en proyectos pequeños ([KmikeyM](https://news.kmikeym.com/public-feedback-private-repo/), [Paper-Giant/feedback](https://github.com/Paper-Giant/feedback)), pero no apareció nada que demuestre que sea habitual ni recomendable.
- [GitLab](https://about.gitlab.com/blog/best-practices-customer-feature-request/) cuenta que las issues separadas para las opiniones se complican y acaban lejos de donde se trabaja.
- [Sentry](https://docs.sentry.io/product/user-feedback/) y [Ybug](https://ybug.io/integrations/github) permiten revisar primero y pasar a GitHub solo lo que se elija.
- Obligaba a guardar una clave más y a sacar de la app lo que escribe la gente, con su texto de privacidad. Un tablero de Trello tendría las mismas pegas.

Así que los mensajes se quedan en la app y se atienden a mano. Lo que merezca trabajo se apunta como una issue normal, con otras palabras y sin datos de nadie.

## 5. Modelo de datos

| Tabla | Para qué |
|---|---|
| `users` | Cuenta: email, hash argon2id, nombre visible, ficha, color e idioma |
| `sessions` | Sesiones en servidor. Se guarda el sha256 del token, nunca el token |
| `invitations`, `invitation_uses` | Registro con invitación (usos máximos y caducidad; opcionalmente ligada a una partida) |
| `server_settings` | Lo que la administración cambia desde la app para todo el servidor, como `registration_open` |
| `access_requests` | Lista de espera (#27), con el registro cerrado: quien no tiene invitación pide acceso, confirma el correo y la administración le da paso con una invitación de un uso |
| `email_tokens` | Enlaces de un solo uso: verificar correo, recuperar contraseña, cambiar correo |
| `legal_acceptances` | Qué versión de los términos y la privacidad aceptó cada usuaria y cuándo |
| `notification_preferences` | Canal (push o email) por tipo de aviso |
| `push_subscriptions` | Dispositivos suscritos a Web Push |
| `games` | Estado de la partida: snapshot JSON del motor, `version`, columnas desnormalizadas (`status`, `current_participant_id`, `turn_deadline`, `reminder_at`) y copia del tablero |
| `game_participants` | Plaza de cada jugadora. `user_id` pasa a NULL si borra la cuenta |
| `game_events` | Historial de la partida. Solo se añaden filas; los eventos guardan datos y el texto lo genera el cliente en su idioma |
| `notifications` | Outbox de avisos |
| `trade_offers` | Ofertas de intercambio pendientes y su resultado |
| `auctions`, `auction_bids` | Plazo y pujas selladas de cada subasta (el motor solo guarda la casilla y la puja mínima) |
| `security_events`, `rate_limit_hits` | Auditoría de seguridad y límite de intentos |
| `reports` | Denuncias (#130) de un mensaje del mural o de una persona: motivo, estado y qué hizo la administración. Guarda el texto del mensaje tal como era al denunciarlo. Los mensajes ocultados por la administración llevan `game_messages.hidden_at` |
| `feedback` | El buzón (v3): lo que alguien le cuenta a la administración, con la versión del servidor, y su única respuesta. Se borra con la cuenta de quien lo escribió. |

Columnas nuevas de la fase 2: `games.activity`, `game_participants.last_seen_seq`, y en `users`: `ui_prefs`, `away_until`, `quiet_start`, `quiet_end` y `timezone`.

### Rendimiento de la base de datos

Repasado en la v2.46.3 con 300 cuentas, 500 partidas y 570.000 eventos inventados, y la misma configuración de MariaDB que en producción.

- **El estado y el tablero van en JSON a propósito.** El motor es puro y lee y escribe el estado entero, y cada partida conserva las reglas con las que empezó. En tablas serían más consultas y más riesgo, sin nada a cambio. Cada partida ocupa unos 40 KB, casi todo su tablero.
- **`game_events` es la tabla que crece.** Toda consulta suya filtra por `game_id`, y así usa `(game_id, seq)` o `(game_id, kind, created_at)`. Filtrar solo por `participant_id` la recorre entera.
- **Una lista no pregunta por cada fila.** Lo que hay que contar de cada partida se cuenta de una vez para todas (`unread_counts`, `unread_by_game`) y las personas se cargan juntas (`selectinload`). `tests/api/test_query_count.py` lo vigila.
- **Sin índices repetidos.** Una restricción de unicidad ya sirve para buscar por sus primeras columnas y para la clave foránea; la misma prueba lo comprueba.
- **Descartado porque no compensa:** un índice por fecha en `rate_limit_hits`. Ahorraría una décima de segundo cada 6 horas y costaría en cada petición con límite.

## 6. Idiomas

- **Interfaz** (`frontend/src/lib/i18n/{es,gl}.ts`): diccionarios tipados. Si a una clave le falta la traducción en gallego, el compilador da error.
- **Historial:** se guarda como datos (`kind` + `data`), así que cada persona lo lee en su idioma.
- **Push y emails:** `backend/src/ptaspoly_api/i18n/{es,gl}.json`, en el idioma de la destinataria.
- **Tablero y cartas:** cada texto lleva `{es, gl}` dentro del YAML.

## 6 bis. Temas y animaciones

- **Temas** (`frontend/src/lib/themes/themes.css`): Tradicional (el de por defecto), Casiña, Burbuja y Rúa. Los retirados (Ría, Minimal, Moderno y Duro) pasan solos al que ocupa su lugar (`RETIRED_SKINS`).
  - Cada tema es un conjunto de variables CSS (`data-skin` y `data-mode` en `<html>`) más unos pocos ajustes por componente; añadir uno es copiar un bloque.
  - Cada tema dice cómo son sus botones y sus tarjetas (`--radius-btn`, `--btn-bw`, `--btn-edge`, `--btn-shadow`, `--btn-edge-2`, `--card-bw`…) y `app.css` tiene una sola regla para todos. La píldora es solo para los botones de Burbuja.
  - Los nombres de las casillas tienen su propia letra (`--f-board`, `--board-case`…): miden de 6 a 11 px y no aguantan ni mayúsculas ni letras muy gordas.
  - `e2e/contrast.mjs` comprueba cada pareja de colores en los cuatro temas, en claro, en oscuro y con alto contraste. Una pareja nueva se añade ahí.
  - Pueden traer su propia paleta de grupos (`--g1…--g8`), con el color del YAML como respaldo.
  - El Tradicional evoca los juegos de mesa clásicos con colores y orden propios: no imita ningún tablero comercial.
- **Lo que es un botón, parece un botón** (`frontend/src/app.css`):
  - solo los enlaces dentro de una frase tienen aspecto de enlace; lo que lleva a otra página puede ser `<a class="btn …">`, y lo que hace algo es siempre `<button>`;
  - principal (`button`), secundario (`.secondary`) y discreto (`.quiet`: borde sin relleno, para cerrar junto a un botón principal);
  - lo que hace perder algo (abandonar, salir de la sala, borrar, cerrar sesión, desactivar avisos) es `.quiet.danger`, en el color de peligro y siempre con el icono `alert`; `lib/buttons.test.ts` lo comprueba. «Denunciar» se queda discreto, sin rojo;
  - una casilla que abre su ficha es una fila entera con una flecha al final, no un nombre subrayado.
- **Las teclas se enseñan discretas** (`KeyHint.svelte` y `kbd` en `app.css`; demo en `design/teclado/demo.html`, rama `demo-teclado`):
  - sin recuadro, a la derecha del botón, con su mismo color y un hueco propio, para que nunca pisen el texto. Un recuadro parecería un botón dentro de otro, y la esquina es de la marca de «elegido»;
  - salen donde hay ratón o panel táctil, o en cuanto se usa una tecla del juego. En el móvil, no;
  - cada una hace siempre lo mismo: **espacio** sigue (tirar, cerrar una carta), los **números** eligen, **Intro** confirma (pujar, pagar, terminar turno), **Escape** vuelve y las **letras** son la inicial de lo que hacen, en cada idioma;
  - el botón dice su tecla en `aria-keyshortcuts` y la partida pulsa el que la tenga (`lib/keys.ts`): lo que se ve y lo que hace no pueden separarse. En una misma pantalla no puede haber dos botones con la misma;
  - ceden ante lo que ya hace cada tecla: escribir, marcar una casilla o pulsar el botón al que se ha llegado con el tabulador. Tras cada paso esperan casi medio segundo, para que una doble pulsación no responda a lo siguiente;
  - se apagan en Ajustes, «Al jugar» (`ui_prefs.shortcuts`): los atajos de una letra o un número tienen que poder quitarse (WCAG 2.1.4).
- **Reglas a mano**: el botón «Reglas» abre lo que tiene de especial cada partida (tiempo por turno, dinero, reglas opcionales) y lleva al manual. La vista 3D y la lupa se quitaron en la v2.18.0: casi nadie las usaba.
- **Animaciones**: dados que se barajan, fichas que avanzan casilla a casilla, carta que se gira, pesetas flotantes, sello de compra y aviso de «¡Te toca!». Se desactivan con «Reducir animaciones» o con `prefers-reduced-motion`. Los sonidos son opcionales y se sintetizan con WebAudio, sin ficheros.
- Las preferencias de apariencia se guardan en la cuenta (`users.ui_prefs`) y en el navegador, para aplicarlas sin parpadeo.
- La galería interactiva para elegir temas está en `design/theme-gallery.html`.

### Bandas sonoras de los tableros

La música del juego se sintetiza en el navegador (`music-engine.ts`). Desde la v3.1, la administración puede subir además pistas a cada tablero (Administración › «Banda sonora»; lámina en `design/v3/banda-sonora-situaciones.webp`):

- **Cuándo suena cada una:** cada pista va a una situación (`moment`): partida normal, puja abierta, cárcel, Perdón divino, Noche de farolas o final. Son las que ya tenían música propia, y si coinciden varias gana la misma de siempre (`momentOf()` en `lib/soundtrack.ts`). Una situación sin pistas usa la música del juego, nunca las de otra.
- **Cómo suena:** al azar y sin repetir hasta que hayan sonado todas las de esa situación (`lib/jukebox.ts`). Cada situación recuerda su canción y el segundo: tras una puja, la de la partida sigue donde iba. Cada persona oye lo suyo. Si ninguna carga, suena la música del juego.
- **También en las partidas en curso:** es música, no reglas, así que no va en `board_snapshot`.
- **Dónde están:** en la base de datos, en trozos de 256 KB, para no cargar nunca una canción entera. Con trozos de 1 MB, 20 personas escuchando a la vez llevaban el servidor a 251 MB de los 256 que tiene; así, 40 se quedan en 197.
- **Por partes:** el servidor entrega el trozo que se le pide (`Range`), porque el iPhone no reproduce audio de otra forma. Solo con la sesión iniciada.
- **Un solo reproductor:** el iPhone da permiso para sonar a cada elemento `<audio>` cuando se toca la pantalla, así que todas las pistas pasan por el mismo. Se le pide el permiso en cuanto se toca la pantalla, aunque en ese momento no suene ninguna: una puja se abre sin que nadie toque nada. Hasta ese toque suena la música del juego.
- **Fuera de las copias de seguridad** (`docs/DEPLOY.md`, sección 6).
- **Qué se acepta:** MP3 y M4A, comprobado leyendo el fichero (`services/audio.py`), nunca por su nombre.

**Los tableros siguen en `config/`,** en el repositorio, y no se suben desde el panel. Se pensó, pero ahí cada cambio pasa las pruebas (textos en los dos idiomas, casillas, cartas) antes de llegar a nadie, y queda su historial.

### La web pública: buscadores, 404 y carga

Salió de contrastar el juego con una lista de 20 comprobaciones antes de publicar una web. Qué es cada cosa y para qué sirve:

| Qué | Para qué | Dónde |
|---|---|---|
| **De `http` a `https`** | `https` es la conexión cifrada. Quien llegue por la dirección sin cifrar pasa a la buena, en vez de ver «404 page not found» | `deploy/k8s/ingress.yaml` (`to-https`) |
| **Título y descripción** | Lo que se lee en la pestaña, en el historial y en los resultados de Google | `<svelte:head>` de cada pantalla; descripciones en `site.*` de `lib/i18n` |
| **`robots.txt`** | La nota que los buscadores leen al llegar: por dónde pueden pasar y dónde está el mapa. Cloudflare añade delante la suya | `lib/site.ts` |
| **`sitemap.xml`** | El mapa: la lista de páginas públicas | `lib/site.ts` (`PUBLIC_PAGES`) |
| **`noindex`** | «Esta página no la enseñes». La lleva todo lo que no esté en `PUBLIC_PAGES`: una pantalla nueva es privada mientras no se diga lo contrario | `routes/+layout.svelte` |
| **404** | La respuesta de «esto no existe». Con un «200» para todo, los robots que buscan fallos creen que hay algo | `frontend/nginx.conf` |
| **`favicon.ico`** | El icono de la pestaña, para lo que no entiende el SVG | `e2e/make-icons.mjs` |

- **`robots.txt` no cierra nada, a propósito.** Un buscador tiene que abrir la página para leer su `noindex`; la ayuda y los textos legales llegan por `/api`; y sin la página de una invitación, WhatsApp no enseña su tarjeta.
- **Una dirección inventada sin extensión** (`/loquesea`) contesta 200: el servidor no conoce las pantallas de la app. La página dice que no existe y lleva `noindex`.
- **El pie espera** mientras haya un `.loading` en la página: sin eso salía arriba y saltaba (0,19 en la portada; lo recomendado es menos de 0,1). Un «Cargando…» nuevo lleva esa clase.
- **Menos ficheros:** `vite.config.ts` junta los pequeños. Portada en un móvil lento simulado, mediana de 5: de 55 peticiones de código a 33, y el título sale en 2,23 s en vez de 2,40.
- **Sin analítica ni aviso de cookies, a propósito:** solo hay una cookie técnica, la política de privacidad promete que no se sigue a nadie, y el panel ya da las cifras de uso.

## 6 ter. Partidas en curso y actualizaciones

Una actualización **nunca cambia cómo se juega una partida ya empezada**. Al empezar, cada partida guarda en su estado:

- una copia de su tablero y sus cartas (`board_snapshot`);
- sus reglas (`state.rules`), con `rules_version`.

**Qué llega a las partidas en curso y qué no:**

| Tipo de cambio | Partidas en curso | Partidas nuevas |
|---|---|---|
| Interfaz: temas, animaciones, chat, avisos, accesibilidad, ayudas visuales | Sí | Sí |
| Correcciones de errores que no mueven dinero ni propiedades | Sí | Sí |
| Reglas, precios, cartas, casillas, dinero inicial o cualquier cosa que dé ventaja o desventaja | **No** | Sí |

**Cómo se hace en el código:**

- **Nueva regla:**
  1. Añade un campo a `Rules` cuyo valor por defecto sea *el comportamiento de antes*, para que una partida guardada sin ese campo siga igual.
  2. Añádelo a `backend/tests/compat/rules_defaults.json`.
  3. Da el comportamiento nuevo a las partidas nuevas de forma explícita (en `GameSettings` o en `start_game`) y sube `RULES_VERSION`.

  El test `test_rule_defaults_never_change` falla si cambia un valor por defecto o aparece un campo sin registrar.
- **Cambio de tablero o cartas:** los YAML de `config/` solo afectan a las partidas que se crean después.
- **Cambio en el formato del estado:** los campos nuevos de `GameState` llevan siempre un valor por defecto.

**Cómo se comprueba:**

- `backend/tests/compat/saved/` guarda estados reales generados por el motor de cada versión publicada (MVP y fase 2), creados con `make_fixtures.py`. Cada versión nueva debe cargarlos sin cambiar nada y seguir jugándolos 300 acciones con los invariantes en orden (`ptaspoly_engine.invariants`). Cuando una versión cambia el formato, se le añaden sus propios estados **y se conservan los viejos**.
- En el CI, `migrate_with_games.py` crea el esquema de la primera versión con partidas dentro, aplica todas las migraciones y ejecuta `check-games`.
- En producción, antes de tocar la base real, cada versión se **ensaya sobre una copia de los datos reales**: migraciones y `check-games` en una base temporal. Después se migra de verdad y se vuelve a ejecutar `check-games`. Si algo falla, la versión no arranca (ver `docs/DEPLOY.md`, sección 5).

## 7. Estructura

```
backend/src/ptaspoly_engine   motor puro (board, state, actions, engine, rent, building, dice, config_loader)
backend/src/ptaspoly_api      API, modelos, seguridad, notificaciones, worker, CLI
backend/alembic             migraciones
backend/tests               engine/ (reglas + simulación) y api/
config/                     tablero, cartas y textos legales (editables)
frontend/                   SvelteKit SPA, service worker, nginx.conf
deploy/k8s + kustomization.yaml   manifiestos de producción
deploy/dev/proxy.conf       proxy local que imita las rutas de Traefik
e2e/smoke.mjs               prueba de extremo a extremo con Playwright
```
