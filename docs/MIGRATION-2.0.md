# Mudanza a la v2.0: de `casina` a PtasPoly

La v2.0 termina el cambio de nombre en todas partes:

| | Hasta la v1.x | Desde la v2.0 |
|---|---|---|
| Dirección | `rexwithluv.dev/casina` | **`ptaspoly.rexwithluv.dev`** (la vieja redirige para siempre) |
| Namespace de Kubernetes | `casina` | `ptaspoly` |
| Imágenes | `ghcr.io/rexwithluv/casina-*` | `ghcr.io/rexwithluv/ptaspoly-*` |
| Variables | `CASINA_*` | `PTASPOLY_*` (las viejas aún valen en la v2.x, con un aviso en el log) |
| Base de datos | `casina` | `ptaspoly` |
| Correo | el tuyo | `avisos@ptaspoly.rexwithluv.dev` (Brevo); respuestas a `hola@` |

**Para quien juega:** tiene que volver a entrar una vez en la dirección nueva (las sesiones van atadas a la dirección) y, si tenía la app instalada en el móvil, quitarla y volver a añadirla. Las partidas, los datos y los avisos activados se conservan.

---

## 1. Antes del corte (sin parar nada)

### 1.1 El subdominio
- En Cloudflare → DNS: registro **CNAME** `ptaspoly` → `rexwithluv.dev`, con el proxy (nube naranja) igual que el dominio principal.
- **Certificado:** con el proxy de Cloudflare, su certificado universal cubre `*.rexwithluv.dev`, así que no hay que pedir nada. Entre Cloudflare y el servidor, Traefik usa su certificado por defecto, como ya pasa con `rexwithluv.dev`. Si algún día pones el modo SSL de Cloudflare en «Full (strict)», necesitarás un certificado de origen en Traefik.

### 1.2 Las imágenes nuevas, públicas
La primera vez que el CI publica `ptaspoly-backend` y `ptaspoly-frontend`, GitHub las crea **privadas**. Tras publicarse la v2.0.0:
GitHub → tu perfil → **Packages** → `ptaspoly-backend` → **Package settings** → **Change visibility** → **Public**. Lo mismo con `ptaspoly-frontend`.
(Si prefieres dejarlas privadas, crea el `imagePullSecret` de `docs/DEPLOY.md`, 1, en el namespace `ptaspoly`.)

### 1.3 Correo que sale de tu dominio (Brevo)
1. Crea una cuenta gratis en **brevo.com** y completa el perfil (nombre, «empresa» = PtasPoly, web = `https://ptaspoly.rexwithluv.dev`). A veces Brevo revisa la cuenta a mano: espera su correo si te lo pide.
2. Arriba a la derecha → **Senders, Domains & Dedicated IPs** → **Domains** → **Add a domain** → `ptaspoly.rexwithluv.dev`.
   - En «Método de configuración» elige **Registros DNS individuales**, **no** la «Configuración gestionada por Brevo». Esa delega todo el DNS de `ptaspoly.rexwithluv.dev` a Brevo con registros NS, y se romperían el CNAME de la app, el proxy de Cloudflare y Email Routing.
   - En «Cómo se añadirán los registros», **Automático**: te lleva a Cloudflare, autorizas y crea los registros él solo. Comprueba después que salen con la nube gris.
   - Si no, añádelos a mano: te da unos pocos registros (TXT `brevo-code:…` y DKIM). Créalos en Cloudflare → DNS con **la nube gris** (solo DNS). Cloudflare añade `.rexwithluv.dev` solo: si Brevo pone `brevo1._domainkey.ptaspoly.rexwithluv.dev`, el nombre es `brevo1._domainkey.ptaspoly`. Luego pulsa *Authenticate* en Brevo (puede tardar unos minutos).
   - Si después te ofrece un «subdominio con marca», pulsa *Omitir*: solo sirve para el seguimiento de enlaces, que no usamos.
3. **Senders** → **Add a sender**: nombre `PtasPoly`, correo `avisos@ptaspoly.rexwithluv.dev`.
4. **SMTP & API** → **SMTP** → **Generate a new SMTP key**. Guarda el **login** y la **clave**: los pide el script del corte. No los guardes en git.

### 1.4 Recibir en `hola@` y `privacidad@` (Cloudflare Email Routing)
1. Cloudflare → `rexwithluv.dev` → **Email** → **Email Routing** → activarlo. En **Settings** → **DNS records**, si el dominio principal tenía `v=spf1 -all`, bórralo (*Conflicting* → *Delete*) y pulsa **Add missing records**. El DMARC `p=reject` del dominio sigue impidiendo suplantaciones.
2. **Settings** → **Subdomains** → añade `ptaspoly.rexwithluv.dev`. Cloudflare crea y gestiona (*Locked*) sus MX y su SPF: no hace falta tocarlos. Brevo envía con su propia dirección de rebote y lo que valida los correos es su DKIM.
3. **Routing rules** → **Create routing rule**, en el dominio `ptaspoly.rexwithluv.dev`, con la acción *Send to an email* y tu Gmail como destino: `hola`, `privacidad` y `avisos` (por si alguien contesta a un aviso sin respetar el `Reply-To`). La primera vez llega a Gmail un correo de verificación de Cloudflare. El *Catch-all* se queda desactivado.
4. Prueba: escribe desde otra cuenta a `hola@ptaspoly.rexwithluv.dev`; tiene que llegar y salir en el *Activity log*.

En Gmail no hay que tocar nada. Opcional: Gmail → Configuración → Cuentas → *Enviar como* `hola@ptaspoly.rexwithluv.dev`, con el SMTP de Brevo, si quieres contestar desde esa dirección.

### 1.5 `deploy/instance.env`
Puedes dejarlo con los nombres viejos (`CASINA_*`): el script los renombra. Lo que sí conviene dejar listo (con el nombre viejo o el nuevo):

```
…_SMTP_HOST=smtp-relay.brevo.com
…_SMTP_PORT=587
…_SMTP_STARTTLS=true
…_SMTP_FROM=PtasPoly <avisos@ptaspoly.rexwithluv.dev>
…_SMTP_REPLY_TO=hola@ptaspoly.rexwithluv.dev
…_PRIVACY_CONTACT=privacidad@ptaspoly.rexwithluv.dev
…_VAPID_SUBJECT=mailto:hola@ptaspoly.rexwithluv.dev
```

## 2. Ensayo (no cambia nada)

En el servidor, en la carpeta del repositorio:

```bash
git pull
```
```bash
scripts/migrate-to-ptaspoly.sh --check
```

Comprueba el acceso al cluster, el namespace y el Secret viejos, `deploy/instance.env` y el DNS, y explica lo que hará.

## 3. El corte (unos minutos sin la app)

```bash
export BREVO_SMTP_USER='tu-login@smtp-brevo.com'
```
```bash
scripts/migrate-to-ptaspoly.sh
```

(Si no exportas `BREVO_SMTP_USER`, lo pregunta; la clave la pide sin mostrarla.) Pide confirmación y hace, en orden:

1. una **copia de seguridad** en `casina` (Job a partir de la copia nocturna);
2. **para la app vieja** (backend, worker y frontend) y su copia nocturna;
3. **vuelca la base de datos** a `migration/` (no va a git);
4. crea **`ptaspoly-secrets`** con los mismos valores, renombrados a `PTASPOLY_*` (las **mismas claves VAPID**: los avisos ya activados siguen llegando), más el SMTP de Brevo;
5. renombra **`deploy/instance.env`** a los nombres nuevos y pone la dirección nueva (guarda el original como `instance.env.v1`);
6. quita los Ingress viejos (los guarda en `migration/`) y hace **`kubectl apply -k .`**;
7. **carga los datos** en la base de datos nueva, arranca la app y comprueba todas las partidas (`check-games`).

Al terminar:
- abre **https://ptaspoly.rexwithluv.dev**, entra y abre una partida;
- abre **https://rexwithluv.dev/casina**: tiene que llevarte a la dirección nueva;
- **correo:** pide un enlace de «olvidé mi contraseña» y mira que llega desde `avisos@` y que al responder va a `hola@`;
- **avisos:** en tu perfil, «Probar aviso».

## 4. Si algo va mal

```bash
scripts/migrate-to-ptaspoly.sh --rollback
```

Para la app nueva, vuelve a poner los Ingress viejos y arranca otra vez la de `casina` con sus datos de antes del corte. Para volver a desplegar la v1.x: `git checkout v1.12.0`.

## 5. Después

- **Avisa a la gente**, por ejemplo: «PtasPoly se muda a https://ptaspoly.rexwithluv.dev. La dirección vieja te lleva sola, pero tendrás que volver a entrar una vez y, si la tenías instalada en el móvil, quitarla y volver a añadirla».
- **Monitorización:** cambia la URL del monitor (UptimeRobot) a `https://ptaspoly.rexwithluv.dev/api/readyz`.
- **A la semana**, si todo va bien:
  ```bash
  scripts/migrate-to-ptaspoly.sh --cleanup
  ```
  borra el namespace `casina` (con su base de datos y sus copias; las nuevas están en `ptaspoly`). Después borra `migration/`.
- **GitHub:** Packages → `casina-backend` y `casina-frontend` → *Delete package*.
- **Brevo, solo desde tu servidor:** cuando ya llegue el primer correo, en Brevo → Security → Authorized IPs añade la IP desde la que sale el servidor y, en SMTP & API, activa el bloqueo de IPs no autorizadas para las claves SMTP. Si alguien consiguiera la clave, no podría usarla desde otro sitio. Hazlo después del corte: con la IP equivocada, los correos fallan.
- **Seguimiento:** en Brevo deja desactivado el seguimiento de aperturas y clics, y no configures el «subdominio con marca»: la app no sigue a nadie.

## 6. Tu carpeta local

```bash
cd .. && mv casina ptaspoly && cd ptaspoly
```
```bash
git remote set-url origin https://github.com/rexwithluv/ptaspoly.git
```
```bash
git pull
```
```bash
rm -rf backend/.venv && cd backend && python -m venv .venv && .venv/bin/pip install -e ".[api,dev]" && cd ..
```

- Si tienes un `.env` para Docker Compose, renombra sus variables: `sed -i 's/^CASINA_/PTASPOLY_/; s#localhost:8080/casina#localhost:8080#' .env`.
- **Compose ya tiene nombre fijo** (`ptaspoly`), así que no depende de la carpeta. La base de datos local de antes está en el volumen `casina_mariadb-data`; la nueva empieza vacía. Para pasar los datos:
  ```bash
  docker compose -p casina up -d mariadb
  ```
  ```bash
  docker compose -p casina exec -T mariadb sh -c 'mariadb-dump -uroot -p"$MARIADB_ROOT_PASSWORD" casina' > /tmp/local.sql
  ```
  ```bash
  docker compose -p casina down && docker compose up -d mariadb
  ```
  ```bash
  docker compose exec -T mariadb sh -c 'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" ptaspoly' < /tmp/local.sql && docker compose up -d
  ```
- La app local está ahora en **http://localhost:8080** (sin `/casina`).
