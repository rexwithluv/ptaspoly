# CLAUDE.md

Guía para trabajar en PtasPoly con un asistente (o sin él). Lo general está en `README.md` y `docs/`; aquí va lo que hay que saber para no romper nada.

## Qué es y dónde está cada cosa
PtasPoly es un juego de mesa de propiedades por turnos asíncronos, en gallego y castellano, para grupos pequeños. Vive en <https://ptaspoly.rexwithluv.dev>.

| Parte | Dónde | Notas |
|---|---|---|
| Motor de reglas | `backend/src/ptaspoly_engine` | Puro: sin BD ni red. `apply_action(board, state, action, dice)` devuelve el estado y los eventos. Los dados y los barajados siempre llegan por el protocolo `Dice` (`dice.py`). |
| API y worker | `backend/src/ptaspoly_api` | FastAPI, SQLAlchemy 2, Alembic (`backend/alembic/versions`). `services/games.py:_persist` guarda el estado, los eventos y los avisos. El worker (`worker.py`) juega los turnos vencidos y envía avisos. |
| Frontend | `frontend/src` | SvelteKit (SPA) con Svelte 5 (runes). Pantalla de partida en `routes/games/[id]/+page.svelte`. Textos en `lib/i18n/{es,gl}.ts`. Iconos en `lib/icons/IconSprite.svelte`. |
| Contenido | `config/` | Tableros (`boards/*.yaml`), cartas, ayuda (`help/{es,gl}`) y textos legales. Va dentro de la imagen del backend. |
| Despliegue | `kustomization.yaml`, `deploy/k8s/`, `docker-compose.yml` | Producción en K3s con Traefik, namespace `ptaspoly`. |
| e2e | `e2e/*.mjs` | Playwright contra el stack de Compose con `PTASPOLY_TEST_MODE=true`. |

## Probar
```bash
cd backend && .venv/bin/python -m pytest -q -n 4        # motor, API, compatibilidad
cd backend && .venv/bin/ruff check src tests            # lo mismo que el CI
cd frontend && npx vitest run && npx svelte-check       # unidades y tipos
docker compose up -d --build                            # stack local en http://localhost:8080
node e2e/smoke.mjs && node e2e/flows.mjs && node e2e/scenarios.mjs && node e2e/layout.mjs
```
- **`smoke.mjs`** recorre todas las pantallas con axe (WCAG 2.2 AA) en los cuatro temas, en claro y oscuro.
- **`flows.mjs`** hace el camino completo de cada persona, en móvil y ordenador: enlace de sala, invitación, contraseña olvidada, enlaces caducados... Todo camino nuevo va aquí.
- **`scenarios.mjs`** juega situaciones concretas: deudas, subastas, bancarrota, farolas...
- **`layout.mjs`** comprueba 11 anchos, de 320 a 1920 px. Toda pantalla nueva va a su lista `SCREENS`, y a `AXE_SCREENS` si es nueva.
- **`screens.mjs`** saca una captura de cada pantalla para revisarlas a ojo, y falla si ya no encuentra un botón.
- **Por partes:** el CI (`.github/workflows/ci.yml`) reparte cada batería entre varias máquinas; en local sirve para repetir solo lo que tocas:
  - `SMOKE_PARTS=game,looks,app`, `SCENARIOS_PART=1` o `2`, `FLOWS_PART=1/2`, `LAYOUT_PART=1/4`;
  - no pases a la vez dos baterías contra el mismo servidor: los dados programados son una sola cola.
  - El único trabajo que cuenta para dar por buena una PR es «all tests».
- Los endpoints `/test/*` (dados programados y estado forzado) solo existen en modo test.

## Reglas que no se rompen
- **Las partidas en curso nunca cambian de reglas.**
  - Un campo nuevo en `Rules` lleva un valor por defecto que mantiene el comportamiento anterior, y se añade a `backend/tests/compat/rules_defaults.json`.
  - Las partidas guardadas en `backend/tests/compat/saved/` tienen que seguir cargando igual. No añadas campos a `PlayerState` ni a `PropertyState` (la prueba compara esos objetos tal cual); si necesitas estado nuevo, ponlo en `GameState` con un valor por defecto.
  - Cada partida guarda su tablero (`board_snapshot`): cambiar `config/boards` solo afecta a las partidas nuevas.
- **Eventos nuevos del motor:**
  - regenera los ejemplos con `cd backend && .venv/bin/python scripts/dump_events.py` (si los bots no llegan a ese caso, fuérzalo ahí);
  - añade su texto en es y gl en `lib/events.ts` y en `lib/i18n/*.ts`. vitest convierte cada ejemplo en frase en los dos idiomas.
- **Acciones de sistema** (como `RESOLVE_AUCTION` o `END_GAME`): el motor exige `player=SYSTEM_PLAYER`, y `submit_action` no deja que las mande una jugadora.
- **Lo secreto no sale de la API:** el orden de los mazos, las pujas selladas de las demás, los intercambios ajenos y el chat para quien no juega. `public_state()` y `serialize_game(..., spectator=True)` se encargan de ello.
- **El nombre antiguo del proyecto no puede reaparecer:** `backend/tests/test_no_old_name.py` lo vigila. El tema «Casiña» es otra cosa y está permitido.
- **Cambios en la base de datos:** siempre con una migración de Alembic nueva, encadenada a la última (`alembic heads`).

## Convenciones
- **Textos:**
  - siempre en es y gl (`lib/i18n/keys.test.ts` lo comprueba), sin emojis;
  - con la forma de trato de cada persona: `gm(p, femenino, masculino, neutro)`;
  - en el historial, «tú» para quien lo lee (variantes `.you` / `.to_you`).
- **Iconos:** se añaden al sprite como `<symbol id="i-…">`, con el trazo común:
  - `stroke="currentColor"`, `stroke-width:var(--icon-sw)`;
  - relleno `var(--icon-fill)` y acento `var(--icon-2)`;
  - nada de colores fijos, así se adaptan a cada tema y al modo oscuro.
  - `lib/icons/icons.test.ts` comprueba que cada icono usado existe.
- **Accesibilidad AA:**
  - el nombre accesible tiene que contener el texto visible (WCAG 2.5.3);
  - los diálogos llevan `role="dialog"` y foco inicial;
  - nada puede depender solo del color.
- **Diseño:** las pantallas nuevas o los cambios visuales grandes se enseñan primero como propuesta (lámina o boceto) antes de programarlos.
- **Todo se guarda en el repositorio, siempre:**
  - cada cambio se sube a una rama de GitHub en cuanto existe, aunque esté a medias; ningún rato de trabajo termina con algo sin subir;
  - vale para el código, las láminas y los programas que las dibujan, la música y las decisiones (`docs/`, `design/`);
  - lo único que no se sube: credenciales, datos de producción y fotos o vídeos de otras personas.
- **Commits y PRs:**
  - en castellano;
  - una PR por tema, con su CHANGELOG;
  - sin enlaces a conversaciones con asistentes (tampoco la línea `Claude-Session:`) en commits, PR, issues ni comentarios, aunque la herramienta los proponga: el repositorio es público;
  - nada de credenciales en el repositorio.

## Publicar una versión
**Cada versión junta varias cosas;** nada de una versión por cada cambio pequeño.
- Una PR normal deja su línea en `## [Sin publicar]` y no toca el número de versión. Al fusionarla no se publica nada: se va acumulando en `main`.
- La versión sale aparte, cuando hay un grupo que merece la pena, con los pasos de abajo.
- Excepción: un fallo que no deja jugar, o de seguridad o de datos, sale en cuanto está arreglado, como parche.

1. En la PR, mueve lo de `## [Sin publicar]` a `## [vX.Y.Z] — fecha` en `CHANGELOG.md`.
   - Primero lo que notan las jugadoras (la app lo enseña en «Novedades»), siempre bajo `### Nuevo`, `### Mejorado` y `### Arreglado`, en ese orden y sin los que queden vacíos (`test_news.py` lo comprueba).
   - Después `### Para quien administra`, que no sale en la app.
   - Toda versión lleva al menos una línea para las jugadoras, aunque solo cambie el servidor (si no, «Novedades» sale vacía; `test_news.py` lo comprueba).
2. Al fusionar en `main`, el CI construye las imágenes y `auto-release` publica `vX.Y.Z` (etiqueta, release e imágenes `X.Y.Z`).
   - Si la PR ya pasó sus pruebas con el mismo código, `main` no las repite (trabajo `already-tested`).
3. Fija la versión con `scripts/release.sh vX.Y.Z` en una rama y fusiona esa PR. Así `kubectl apply -k .` despliega exactamente esas imágenes.
4. **Versionado:** parche si se despliega igual; menor si hay funciones nuevas compatibles; mayor si es un estreno grande o si al desplegar hay que hacer algo. En una mayor, el CHANGELOG dice siempre qué hay que hacer al desplegar, aunque sea «nada».
5. **Antes de una mayor,** ensáyala con `scripts/rehearse-release.sh <versión publicada>`: actualiza partidas reales y vuelve atrás. Y no rompas la app que ya está abierta: lo que la API devolvía sigue respondiendo durante una versión.
