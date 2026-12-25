# PtasPoly

Juego de mesa web de compra-venta de propiedades, **por turnos y asíncrono**, para un grupo pequeño de amigas (3-6). Cada una juega su turno cuando puede y la app avisa con un «¡te toca!». Mecánicas clásicas de este tipo de juegos, con tablero, cartas y textos propios, en tono gallego y con humor.

> El juego se llama **PtasPoly** y vive en <https://ptaspoly.rexwithluv.dev> (hasta la v1.x se llamaba internamente «casina»; la v2.0 lo cambió en todas partes, ver [docs/MIGRATION-2.0.md](docs/MIGRATION-2.0.md)). Para cambiar el nombre visible hay que tocar dos sitios con el mismo valor:
> - `PTASPOLY_APP_NAME` en el backend (`deploy/instance.env` o `docker-compose.yml`): emails y avisos push.
> - `APP_NAME` al construir la imagen del frontend (`build-args` en `.github/workflows/ci.yml`; en local, `PUBLIC_APP_NAME=… npm run build`): la interfaz, la pestaña del navegador y el icono instalado.
>
> Si lo sirves en otra dirección, ponla en `SITE_URL` al construir esa misma imagen: es la que usa la tarjeta que sale al compartir un enlace.

## Qué hay

| Parte | Tecnología | Dónde |
|---|---|---|
| Motor de reglas (puro, sin web ni BD) | Python + Pydantic | `backend/src/ptaspoly_engine` |
| API, cuentas, notificaciones, worker | FastAPI, SQLAlchemy 2, MariaDB, Alembic | `backend/src/ptaspoly_api` |
| Interfaz (PWA, móvil primero, es/gl) | SvelteKit (SPA estática) + nginx | `frontend/` |
| Tablero, cartas y textos legales editables | YAML / Markdown | `config/` |
| Despliegue | Docker Compose (local), Kustomize + K3s/Traefik (producción) | `docker-compose.yml`, `kustomization.yaml`, `deploy/k8s/` |
| CI/CD | GitHub Actions → GHCR | `.github/workflows/ci.yml` |

Temas: Tradicional, Casiña, Burbuja y Rúa, con modo oscuro y alto contraste. Cada jugadora elige el suyo en Ajustes → Apariencia. Para comparar los temas está la galería `design/theme-gallery.html`: se abre directamente en el navegador.

Documentación:

- [CLAUDE.md](CLAUDE.md): lo imprescindible para trabajar en el código (estructura, pruebas, reglas que no se rompen y cómo publicar).
- [docs/DESIGN.md](docs/DESIGN.md): arquitectura, turnos asíncronos, notificaciones y modelo de datos.
- [docs/DEPLOY.md](docs/DEPLOY.md): despliegue en tu K3s paso a paso.
- [docs/SECURITY.md](docs/SECURITY.md): medidas de seguridad y riesgos aceptados.
- [docs/PRIVACY-OPS.md](docs/PRIVACY-OPS.md): RGPD en la práctica (registro de tratamientos, brechas).

## Probarlo en local

Hace falta Docker con Compose v2.

```bash
cp .env.example .env
```

Opcional, para probar los avisos push, genera las claves VAPID y pégalas en `.env`:

```bash
python3 scripts/generate_vapid_keys.py
```

```bash
docker compose up -d --build
```

```bash
docker compose exec backend python -m ptaspoly_api.cli create-invite --admin
```

Abre el enlace que imprime el último comando y crea la primera cuenta. La app está en <http://localhost:8080> y los correos que envía se ven en <http://localhost:8025> (mailpit).

En `localhost` los avisos push funcionan en Chrome y Firefox de escritorio. En el móvil necesitas HTTPS, es decir, producción.

## Desarrollo

Backend:

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[api,dev]'
```

```bash
cd backend && .venv/bin/pytest
```

Por defecto los tests de la API usan SQLite. Para ejecutarlos contra MariaDB, exporta `TEST_DATABASE_URL=mysql+pymysql://…`.

Frontend:

```bash
cd frontend && npm ci && npm run dev
```

`npm run dev` redirige `/api` a `localhost:8000`.

Pruebas de extremo a extremo (necesitan el stack de Compose levantado con `PTASPOLY_TEST_MODE=true` y Playwright):

```bash
node e2e/smoke.mjs      # todas las pantallas, con axe (accesibilidad AA), en los cuatro temas
node e2e/flows.mjs      # las formas de entrar: enlaces, invitaciones, contraseña olvidada…
node e2e/scenarios.mjs  # situaciones de juego: Cruising, deudas, bancarrota, revancha…
node e2e/layout.mjs     # maquetación de 320 a 1920 px (también escritorio a media pantalla)
node e2e/screens.mjs    # capturas de cada pantalla en móvil y escritorio, para revisar a ojo
```

**Toda pantalla nueva tiene que verse bien en móvil, tablet y escritorio**, incluido un navegador a media pantalla. `e2e/layout.mjs` lo comprueba en 11 anchos: sin scroll lateral, sin botones cortados, fuera de la pantalla o tapados, con su texto entero y sin que se pisen. Si añades una pantalla, añádela a su lista `SCREENS`.

## Editar el tablero y las cartas

- `config/boards/*.yaml`: casillas, grupos de color, precios y alquileres de cada tablero.
- `config/cards/*.yaml`: textos y efectos de las cartas.
- `config/help/{es,gl}/rules.md`: la página «Cómo se juega». Sus dibujos se ponen con `![descripción](fig:turno)` y viven en `frontend/src/lib/components/help/`.
- `config/legal/`: textos legales (ver `docs/PRIVACY-OPS.md`).

Cada partida guarda una copia del tablero al crearse, así que los cambios no afectan a las partidas que ya están en marcha.

- **En local:** reinicia el backend.
- **En Kubernetes:** `config/` va **dentro de la imagen del backend**, así que llega con la siguiente versión (`docs/DEPLOY.md`, 5). Así los textos siempre corresponden a la versión desplegada: un `git pull` no cambia lo que ven las jugadoras.

Para añadir otro tablero, crea `config/boards/otro.yaml` (con `id: otro`). Aparecerá como opción al crear una partida.

## Licencia

PtasPoly es software libre.

- **Código**: [GNU AGPL v3](LICENSE) o posterior (`AGPL-3.0-or-later`). Puedes usarlo, estudiarlo, cambiarlo y compartirlo. Si montas tu propia instancia con cambios para que juegue otra gente, tienes que ofrecerle el código de tu versión con la misma licencia. Para eso está el enlace «Código fuente» del pie de la app: apúntalo a tu repositorio con `PUBLIC_SOURCE_URL`.
- **Contenidos**: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt). Son los tableros, las cartas, la ayuda y los textos legales (`config/`), los iconos (`frontend/src/lib/icons/`), el logo y el sello (`frontend/src/lib/brand-mark.ts` y los iconos de la app). Se pueden reutilizar citando a PtasPoly (@rexwithluv) y compartiendo con la misma licencia.
- **De terceros**: las tipografías (`@fontsource`) tienen la SIL Open Font License y cada dependencia, su propia licencia.

Las mecánicas del juego son genéricas; los tableros, las cartas y los textos son originales.
