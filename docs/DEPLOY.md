# Despliegue en K3s (ptaspoly.rexwithluv.dev)

Todo va en el namespace `ptaspoly`, en su propio subdominio. No se toca nada de las demás apps: en `rexwithluv.dev` y `www.rexwithluv.dev` solo se reclama la ruta antigua `/casina`, que redirige para siempre a la dirección nueva.

> **¿Vienes de la v1.x (`rexwithluv.dev/casina`, namespace `casina`)?** Sigue [MIGRATION-2.0.md](MIGRATION-2.0.md).

## 0. Requisitos y comprobaciones

1. **Que el subdominio llegue al servidor y tenga certificado.** En Cloudflare, un registro `ptaspoly` hacia el VPS (como el de `rexwithluv.dev`). Comprueba el certificado con `curl -vI https://ptaspoly.rexwithluv.dev 2>&1 | grep -i -E 'subject|issuer|expire'` (antes del despliegue dará 404, pero el certificado debe cubrir el subdominio).
2. **Que la etiqueta de los pods de Traefik coincida** con la que usa la NetworkPolicy `allow-traefik`:

   ```bash
   kubectl -n kube-system get pods -l app.kubernetes.io/name=traefik
   ```

   Si no aparece ningún pod, mira sus etiquetas reales y ajusta `deploy/k8s/networkpolicies.yaml`:

   ```bash
   kubectl -n kube-system get pods --show-labels | grep traefik
   ```

3. **TLS.** Tus otras apps usan `router.tls: "true"` sin cert-manager, y este Ingress copia ese patrón: usa el mismo certificado o resolver que ya tenga configurado tu Traefik. Si quieres saber de dónde sale ese certificado:

   ```bash
   kubectl -n kube-system get deploy traefik -o yaml | grep -iE "certresolver|acme|tls"
   ```

   ```bash
   kubectl get helmchartconfig -A -o yaml | grep -iE "certresolver|acme"
   ```

   ```bash
   kubectl get tlsstore -A
   ```

## 1. Imágenes en GHCR

Cada push a `main` ejecuta `.github/workflows/ci.yml`. Pasa los tests y publica dos imágenes para amd64 (la arquitectura del VPS; si algún día usas ARM, añade `linux/arm64` en `platforms` del workflow):

- `ghcr.io/rexwithluv/ptaspoly-backend:{latest, sha-xxxxxxx}`
- `ghcr.io/rexwithluv/ptaspoly-frontend:{latest, sha-xxxxxxx}`

Por defecto los paquetes de GHCR son **privados**. Hay dos opciones:

- **Hacerlos públicos.** En GitHub: tu perfil → Packages → `ptaspoly-backend` → Package settings → Change visibility. Repite con `ptaspoly-frontend`.
- **Mantenerlos privados** y crear un `imagePullSecret` con un token con permiso `read:packages`:

  ```bash
  kubectl -n ptaspoly create secret docker-registry ghcr --docker-server=ghcr.io --docker-username=rexwithluv --docker-password=<TOKEN>
  ```

  Después añade `imagePullSecrets: [{ name: ghcr }]` a los tres Deployments, o con un parche en `kustomization.yaml`.

**Comprobar que una imagen es la que construyó el CI.** Cada imagen lleva una procedencia firmada (qué commit y qué workflow la construyeron) y su inventario de componentes (SBOM). Antes de desplegar una versión puedes verificarla con la CLI de GitHub:

```bash
gh attestation verify oci://ghcr.io/rexwithluv/ptaspoly-backend:1.10.1 --owner rexwithluv
gh attestation verify oci://ghcr.io/rexwithluv/ptaspoly-frontend:1.10.1 --owner rexwithluv
```

**Imágenes antiguas.** `.github/workflows/cleanup.yml` borra cada lunes las imágenes `sha-xxxxxxx` de más de 30 días, conservando siempre las 10 más recientes. Las versiones (`1.10.1`, `v1.10.1`) y `latest` no se tocan nunca. Para ver qué borraría, lánzalo a mano desde *Actions* con «dry run».

## 2. Secretos (una sola vez)

```bash
kubectl create namespace ptaspoly
```

```bash
cp deploy/k8s/secret.example.env secret.env
```

Edita `secret.env`:

- `MARIADB_PASSWORD` y `MARIADB_ROOT_PASSWORD`: usa solo letras y números, porque van dentro de una URL. Puedes generarlas así:

  ```bash
  openssl rand -hex 24
  ```

- `PTASPOLY_VAPID_PUBLIC_KEY` y `PTASPOLY_VAPID_PRIVATE_KEY`: genéralas con el script de abajo y **guárdalas bien**. Si cambian, todas las suscripciones push dejan de valer.

  ```bash
  python3 scripts/generate_vapid_keys.py
  ```

- `PTASPOLY_SMTP_USER` y `PTASPOLY_SMTP_PASSWORD`: las credenciales de tu proveedor SMTP. Opciones gratuitas: Gmail con una contraseña de aplicación, o Brevo.
- `PTASPOLY_TOTP_KEY`: la clave que cifra los secretos de la verificación en dos pasos. Genérala **una vez** y guárdala bien; si cambia, se desactiva la de todo el mundo.

  ```bash
  openssl rand -base64 32 | tr '+/' '-_'
  ```

  Sin ella, la verificación en dos pasos no se ofrece y el panel de administración no la pide. Con ella, quien administra tiene que activarla antes de usar el panel.

Crea el Secret y borra el fichero local:

```bash
kubectl -n ptaspoly create secret generic ptaspoly-secrets --from-env-file=secret.env
```

```bash
shred -u secret.env
```

`secret.env` está en `.gitignore`; no lo subas nunca.

**Añadir la clave de la verificación en dos pasos a un Secret que ya existe** (desde v2.5.0):

```bash
kubectl -n ptaspoly patch secret ptaspoly-secrets --type merge -p "{\"stringData\":{\"PTASPOLY_TOTP_KEY\":\"$(openssl rand -base64 32 | tr '+/' '-_')\"}}"
```

```bash
kubectl -n ptaspoly rollout restart deployment/backend
```

Después, entra en Ajustes → Seguridad y actívala antes de volver al panel de administración. Si alguien pierde el móvil y los códigos de recuperación, se la quitas desde el panel, en Usuarias. Si eres tú quien la pierde y no hay nadie más que administre: `kubectl -n ptaspoly exec deploy/backend -- python -m ptaspoly_api.cli reset-2fa tu@correo`.

## 3. Configuración no secreta

Los ajustes de tu instancia viven en `deploy/instance.env`, que git ignora: `git pull` nunca choca con ellos. Créalo una vez a partir del ejemplo:

```bash
cp deploy/instance.env.example deploy/instance.env
```

Edita en él:

- `PTASPOLY_VAPID_SUBJECT`: tu email, por ejemplo `mailto:tu@correo.com`.
- `PTASPOLY_SMTP_HOST`, `PTASPOLY_SMTP_PORT`, `PTASPOLY_SMTP_FROM`.
- `PTASPOLY_PRIVACY_CONTACT` y `PTASPOLY_DATA_CONTROLLER`: aparecen en la política de privacidad.

Sin ese fichero, `kubectl apply -k .` falla avisando de que falta `deploy/instance.env`. Así nunca se despliega con los valores de ejemplo por error.

**Si ya tenías estos valores en `kustomization.yaml`** (antes de esta versión), haz esta migración una sola vez, **antes** de `git pull`:

```bash
git fetch origin
```

```bash
git show origin/main:scripts/instance-env-from-kustomization.py | python3 - kustomization.yaml
```

```bash
git checkout -- kustomization.yaml
```

```bash
git pull
```

El script copia tus valores a `deploy/instance.env` y nunca sobrescribe uno que ya exista. Compruébalo con `cat deploy/instance.env` antes de aplicar.

## 4. Desplegar

Desde la raíz del repo:

```bash
kubectl apply -k .
```

```bash
kubectl -n ptaspoly get pods -w
```

Cuando todo esté en `Running`, crea tu invitación de administradora:

```bash
kubectl -n ptaspoly exec deploy/backend -- python -m ptaspoly_api.cli create-invite --admin
```

Abre el enlace que imprime, regístrate y desde tu perfil invita a tus amigas.

## 4 bis. Usar una MariaDB externa

Si ya tienes una MariaDB, puedes prescindir del StatefulSet:

1. Crea la base de datos y el usuario en ella. Usa una contraseña de letras y números y ponla en el Secret como `MARIADB_PASSWORD`.
2. En `deploy/instance.env`, cambia `PTASPOLY_DB_HOST`, `PTASPOLY_DB_NAME` y `PTASPOLY_DB_USER`.
3. Quita `deploy/k8s/mariadb.yaml` de `resources` y la NetworkPolicy `mariadb-clients` de `deploy/k8s/networkpolicies.yaml`.
4. Si la base de datos está fuera del clúster, comprueba que el VPS puede llegar a ella.

## 5. Actualizar y volver atrás

`kustomization.yaml` fija la versión desplegada. Puede ser una **versión publicada** (`1.2.0`, de la etiqueta `v1.2.0`) o las imágenes de un commit (`sha-xxxxxxx`), que el CI publica en cada push a `main`. Así `kubectl apply -k .` despliega exactamente esa versión, y un pod que se reinicia nunca coge por sorpresa otra distinta. La versión que está funcionando se ve en el pie de la app y en `/healthz`.

**Publicar una versión (SemVer).** Basta con un PR que, en `CHANGELOG.md`, mueva lo de «Sin publicar» a una sección `## [vX.Y.Z] — fecha`. Al fusionarlo, el CI de `main` (job `auto-release`):
1. construye las imágenes `X.Y.Z` con esa versión visible en la app;
2. crea la etiqueta `vX.Y.Z`;
3. publica la release en GitHub con las notas de esa sección.

Cuando termine, fija esa versión:

```bash
git pull
```

```bash
scripts/release.sh vX.Y.Z
```

Subir a mano una etiqueta `v*` también funciona (`git tag -a vX.Y.Z -m vX.Y.Z` y `git push origin vX.Y.Z`).

Para elegir el número:
- `PARCHE` para arreglos;
- `MENOR` para funciones nuevas;
- `MAYOR` si es un estreno grande o si el despliegue exige un paso manual. El `CHANGELOG.md` dice cuál, o que no hay ninguno. Antes, ensáyala con `scripts/rehearse-release.sh <versión publicada>`.

**Actualizar a lo último de `main`** (sin esperar a una versión): Primero espera a que el CI de `main` esté en verde, porque publica las imágenes. Después, desde la raíz del repo:

```bash
scripts/release.sh
```

```bash
git push
```

```bash
kubectl apply -k .
```

`scripts/release.sh <commit>` despliega un commit concreto. El script cambia el tag de las dos imágenes, comprueba que Kustomize sigue funcionando y hace el commit.

**Volver a la versión anterior** (cambia el tag, hace el commit y aplica):

```bash
scripts/rollback.sh
```

Las migraciones solo añaden tablas y columnas, así que la versión anterior funciona con la base de datos tal y como está. Si ejecutas el script dos veces, vuelves a donde estabas.

**Volver atrás también con los datos**, si los datos se han estropeado:

```bash
scripts/rollback.sh --with-data
```

1. Pide confirmación escribiendo `restaurar`.
2. Para el backend y el worker.
3. Guarda el estado actual como `pre-rollback-*.sql.gz`, por si te arrepientes.
4. Vacía la base y carga la copia `pre-release-*` más reciente, la que se hizo justo antes de arrancar la versión actual.
5. Vuelve a la versión anterior.

**Se pierde lo jugado desde esa copia.** Ojo: si el backend se reinició después de la actualización (un reinicio del VPS, por ejemplo), la copia `pre-release` más reciente ya es posterior a la actualización; en ese caso elige una anterior. Para elegir otra copia, añade `--file ptaspoly-AAAAMMDD-HHMMSS.sql.gz`; la sección 6 explica cómo ver las que hay.

### Qué pasa al arrancar una versión nueva

Antes de que la versión nueva atienda a nadie, el backend ejecuta estos pasos (initContainers):

1. **`backup`:** una copia de la base de datos tal como estaba (`pre-release-*.sql.gz`; se guardan las 5 últimas).
2. **Ensayo** (`rehearsal-load`, `rehearsal`, `rehearsal-drop`):
   - carga esa copia en una base temporal `ptaspoly_rehearsal`;
   - aplica allí las migraciones de la versión nueva y comprueba todas las partidas;
   - borra la base temporal.

   Si algo falla aquí, **la base de datos real no se ha tocado**. Necesita `MARIADB_ROOT_PASSWORD` en el Secret: solo root puede crear otra base. Sin ella, el ensayo se salta.
3. **`migrate`:** las migraciones en la base real (`alembic upgrade head`).
4. **`check-games`:** carga **todas** las partidas guardadas con el código nuevo y comprueba que se pueden seguir jugando (dinero, dueños, turnos, subastas…).

Si cualquiera falla, el pod nuevo no arranca y **la versión anterior sigue sirviendo**; nadie nota nada. Para ver qué partida falla y por qué:

```bash
kubectl -n ptaspoly get pods -l app.kubernetes.io/name=backend
```

```bash
kubectl -n ptaspoly logs <pod-nuevo> -c rehearsal
```

```bash
kubectl -n ptaspoly logs <pod-nuevo> -c check-games
```

(Usa el nombre del pod más reciente: `logs deploy/backend` puede coger el antiguo.)

Las migraciones siempre son compatibles con la versión anterior (solo añaden columnas o tablas), así que la versión vieja funciona sobre la base de datos ya migrada. Si quieres volver al estado exacto de antes, restaura la copia `pre-release` (sección 6).

## 6. Copias de seguridad

Son automáticas:

- **Cada noche a las 04:17** (hora de Madrid), el CronJob `backup` guarda `ptaspoly-AAAAMMDD-HHMMSS.sql.gz` y conserva las **14** últimas.
- **Antes de cada actualización**, el paso `backup` guarda `pre-release-*.sql.gz` y conserva las **5** últimas.

`mariadb-dump --single-transaction` lee una foto coherente sin bloquear la partida, así que se puede hacer con gente jugando. Una copia a medias se descarta (falla el job) y las anteriores se mantienen.

Las copias viven en el PVC `ptaspoly-backups` (2Gi), que está **en el mismo disco del VPS**: protegen de errores y de actualizaciones fallidas, no de perder el disco. Para eso está la copia fuera del servidor, más abajo.

**Imágenes del chat (#253).** Se guardan en la base de datos (tabla `game_message_images`) y entran en cada copia casi sin comprimir: con las 19 copias, cada MB de imágenes ocupa unos 19 MB en `ptaspoly-backups`. Por eso todas juntas tienen un techo, `PTASPOLY_CHAT_IMAGES_MAX_MB` (60 por defecto, unos 1,2 GB en copias como mucho; `0` las desactiva). Si lo subes, agranda antes el PVC o guarda menos copias. La limpieza las borra 30 días después de que termine o se archive su partida (`PTASPOLY_RETENTION_CHAT_IMAGE_DAYS`, 30 por defecto; la política de privacidad lo dice), así que el espacio se va liberando; en las copias siguen hasta que estas se renuevan (14 noches las nocturnas, 5 versiones las `pre-release`). Para ver cuánto ocupan:

```bash
kubectl -n ptaspoly exec mariadb-0 -- sh -c 'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" ptaspoly -e "SELECT COUNT(*) imagenes, ROUND(SUM(size)/1048576, 1) mb FROM game_message_images"'
```

**Ver las copias y si la última salió bien:**

```bash
kubectl -n ptaspoly get cronjob backup
```

```bash
kubectl -n ptaspoly get jobs -l app.kubernetes.io/name=backup
```

**Hacer una copia ahora mismo:**

```bash
kubectl -n ptaspoly create job --from=cronjob/backup backup-manual-$(date +%s)
```

**Descargar una copia a tu ordenador.** Abre un pod temporal con el volumen montado:

```bash
kubectl -n ptaspoly run backup-shell --rm -i --tty --restart=Never --image=busybox:1.36 --overrides='{"spec":{"securityContext":{"runAsUser":10001,"runAsGroup":10001},"volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"ptaspoly-backups"}}],"containers":[{"name":"backup-shell","image":"busybox:1.36","stdin":true,"tty":true,"command":["sh"],"volumeMounts":[{"name":"b","mountPath":"/backups"}]}]}}'
```

Dentro verás los ficheros con `ls -lh /backups`. Desde otra terminal, cópialo (cambia el nombre por el que quieras):

```bash
kubectl -n ptaspoly cp backup-shell:/backups/ptaspoly-20261128-041700.sql.gz ./ptaspoly-20261128-041700.sql.gz
```

Sal del pod con `exit` y se borra solo.

**Restaurar una copia.** Lo más fácil es `scripts/rollback.sh --with-data` (sección 5). A mano: para el backend y el worker para que nadie juegue mientras tanto:

```bash
kubectl -n ptaspoly scale deploy/backend deploy/worker --replicas=0
```

Carga la copia que descargaste:

```bash
gunzip -c ptaspoly-20261128-041700.sql.gz | kubectl -n ptaspoly exec -i mariadb-0 -- sh -c 'mariadb -uroot -p"$MARIADB_ROOT_PASSWORD" ptaspoly'
```

Vuelve a arrancar. `check-games` revisará las partidas restauradas antes de abrir:

```bash
kubectl -n ptaspoly scale deploy/backend deploy/worker --replicas=1
```

### Copia cifrada fuera del servidor (opcional)

Después de cada copia nocturna, el CronJob puede subirla **cifrada** (con restic) a un almacenamiento de fuera. Está apagado hasta que pongas sus claves. Guarda 7 diarias, 4 semanales y 6 mensuales. Si la subida falla, la copia local ya está hecha, y Healthchecks.io te avisa (sección 7).

1. Crea un *bucket* privado en un almacenamiento compatible con S3, en la Unión Europea. Por ejemplo, Backblaze B2, que tiene 10 GB gratis: en `eu-central-003`, con una clave de aplicación que solo valga para ese *bucket* (lectura y escritura).
2. Genera la contraseña de cifrado y **guárdala también en tu gestor de contraseñas**. Sin ella, las copias no se pueden abrir:

   ```bash
   openssl rand -base64 32
   ```

3. Añade las cuatro cosas al Secret, en tu servidor:

   ```bash
   kubectl -n ptaspoly patch secret ptaspoly-secrets --type merge -p '{"stringData":{"PTASPOLY_OFFSITE_REPOSITORY":"s3:https://s3.eu-central-003.backblazeb2.com/NOMBRE-DEL-BUCKET","PTASPOLY_OFFSITE_PASSWORD":"…","PTASPOLY_OFFSITE_KEY_ID":"…","PTASPOLY_OFFSITE_KEY":"…"}}'
   ```

4. Haz una copia ahora y mira que ha subido:

   ```bash
   kubectl -n ptaspoly create job --from=cronjob/backup backup-offsite-1
   ```

   ```bash
   kubectl -n ptaspoly logs -f job/backup-offsite-1 -c offsite
   ```

   Tiene que acabar en `no errors were found`.

5. Añade ese proveedor a `config/legal/{es,gl}/privacy.md` y a `docs/PRIVACY-OPS.md`: guarda datos de la gente, aunque no los pueda leer.

**Recuperar una copia de fuera,** desde cualquier ordenador con [restic](https://restic.net). Conviene ensayarlo una vez. Pon las mismas cuatro cosas en el entorno (`RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY`) y:

```bash
restic snapshots
```

```bash
restic restore latest --target ./copia
```

El fichero queda en `./copia/backups/`. Cárgalo como en «Restaurar una copia».

El volumen de MariaDB usa `local-path`: los datos viven en el disco del nodo (`/var/lib/rancher/k3s/storage/…`). Si borras el namespace, se borran los datos **y las copias**.

## 7. Monitorización (opcional, gratis)

Tres avisos te dicen si algo se para, sin tener que estar mirando. Se configuran una vez y tardan unos 10 minutos.

**1. Que la app responde (UptimeRobot, gratis):**
1. Crea una cuenta en uptimerobot.com y añade un monitor **HTTP(s)** con la URL `https://ptaspoly.rexwithluv.dev/api/readyz`, cada 5 minutos.
2. Elige cómo avisarte: email o la app del móvil.

`readyz` responde `200` solo si el backend funciona y llega a la base de datos.

**2. Que el worker trabaja y 3. que la copia nocturna se hizo (Healthchecks.io, gratis):**
1. Crea una cuenta en healthchecks.io.
2. Crea dos *checks*:
   - **worker:** periodo 5 minutos, margen 10 minutos;
   - **copia nocturna:** horario cron `17 4 * * *`, zona `Europe/Madrid`, margen 1 hora.
3. Copia la URL de cada uno (`https://hc-ping.com/…`) y añádelas al Secret:

   ```bash
   kubectl -n ptaspoly patch secret ptaspoly-secrets --type merge -p '{"stringData":{"PTASPOLY_HEALTHCHECK_WORKER_URL":"https://hc-ping.com/…","PTASPOLY_HEALTHCHECK_BACKUP_URL":"https://hc-ping.com/…"}}'
   ```

   ```bash
   kubectl -n ptaspoly rollout restart deploy/worker
   ```

A partir de ahí:
- el worker avisa cada 5 minutos de que sigue vivo, y al momento si una vuelta falla (`/fail`);
- la copia avisa solo cuando terminó bien, también la de fuera del servidor si está puesta;
- si un aviso no llega a tiempo, Healthchecks.io te escribe.

Sin estas URLs no se envía nada.

**Logs.** En producción el backend y el worker escriben una línea JSON por evento. Cada petición lleva un `request_id`, que también se devuelve en la cabecera `X-Request-ID`. Para ver los errores recientes:

```bash
kubectl -n ptaspoly logs deploy/backend -c api --since=1h | grep -E '"level": "(warning|error)"'
```

## 8. El buzón en GitHub (opcional)

Cada mensaje del buzón crea una issue, **sin decir quién lo escribió**, en un repositorio privado tuyo. Desde allí vuelve cómo va: quien escribió ve «En ello» o «Hecho» y recibe un aviso cuando está. Nada se contesta ni se cierra solo.

1. **Crea un repositorio privado** en GitHub, por ejemplo `ptaspoly-buzon`. Si no es privado, no se envía nada.
2. **Crea una clave limitada** en [github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new):
   - *Repository access*: «Only select repositories», y solo ese repositorio;
   - *Permissions*: «Issues», «Read and write». «Metadata» se añade sola;
   - tiene que crearla la cuenta dueña del repositorio: es la única que puede borrar issues.
3. **Guárdala en el Secret.** El primer comando la pide sin enseñarla ni dejarla en el historial:

   ```bash
   read -rs CLAVE
   ```

   ```bash
   kubectl -n ptaspoly patch secret ptaspoly-secrets --type merge -p "{\"stringData\":{\"PTASPOLY_MAILBOX_TOKEN\":\"$CLAVE\"}}"; unset CLAVE
   ```

4. **Pon el repositorio** en `deploy/instance.env`:

   ```bash
   echo 'PTASPOLY_MAILBOX_REPO=tu-usuario/ptaspoly-buzon' >> deploy/instance.env
   ```

5. **Aplica:**

   ```bash
   kubectl apply -k .
   ```

| En la issue | Lo que ve quien escribió |
|---|---|
| Abierta | Recibido |
| Con la etiqueta `en-ello` | En ello |
| Cerrada como completada, con un hito `v3.2.0` | «Hecho» y un aviso, cuando esa versión esté desplegada. Hasta entonces, «En ello» |
| Cerrada como completada, sin hito de versión | «Hecho» y un aviso, en unos minutos |
| Cerrada como no planeada o duplicada | «Leído», sin aviso |

- **Al cerrar la issue,** el mensaje pasa a «Archivados» en el panel, y aún puedes contestarlo. Si la vuelves a abrir, vuelve a «Sin contestar».
- **Borradores:** el último comentario que empiece por `Borrador:` aparece en el panel, listo para revisarlo y enviarlo.
- **No cambies la primera línea** de la issue: es la que la une a su mensaje.
- **Los cambios tardan** hasta 5 minutos en verse en la app.
- **Si algo falla** (la clave caducó, el repositorio no existe o es público), lo dice el resumen de Administración. Los mensajes esperan y salen al arreglarlo.
- **Para dejarlo,** quita `PTASPOLY_MAILBOX_REPO` y aplica. Las issues que ya existan se quedan en GitHub.

## 9. Recursos

| Pod | requests | limits |
|---|---|---|
| backend | 50m / 128Mi | 500m / 256Mi |
| worker | 20m / 96Mi | 300m / 256Mi |
| frontend | 10m / 16Mi | 100m / 64Mi |
| mariadb | 50m / 192Mi | — / 512Mi |
| backup (unos segundos al día) | 20m / 64Mi | 500m / 256Mi |

## 10. Problemas frecuentes

- **`ImagePullBackOff`:** los paquetes de GHCR son privados (ver el paso 1).
- **Error 502 o timeout desde fuera:** comprueba la NetworkPolicy `allow-traefik` (paso 0.2). Para descartarla, bórrala temporalmente:

  ```bash
  kubectl -n ptaspoly delete networkpolicy allow-traefik
  ```

- **El backend no arranca y en el log de `migrate` aparece "Access denied":** las contraseñas del Secret no coinciden con las de una base de datos ya creada. Las variables de MariaDB solo se aplican la primera vez que arranca con el volumen vacío.

  ```bash
  kubectl -n ptaspoly logs deploy/backend -c migrate
  ```

- **El backend nuevo no arranca y `check-games` dice `BROKEN game …`:** esa versión rompería esa partida, así que no se ha puesto en marcha y sigue la anterior. Vuelve a fijar el tag anterior en `kustomization.yaml` y avísame con el log.
- **El job `backup` falla:** mira su log. Si usas una MariaDB externa, ajusta la NetworkPolicy `backup-egress`.

  ```bash
  kubectl -n ptaspoly logs job/<nombre-del-job>
  ```

- **No llegan avisos push:** revisa los logs del worker y que las claves VAPID estén en el Secret. En iPhone, la app tiene que estar añadida a la pantalla de inicio.

  ```bash
  kubectl -n ptaspoly logs deploy/worker
  ```

- **Sesiones distintas con y sin `www`:** no debería pasar. El Ingress `ptaspoly-www` redirige `www.ptaspoly.rexwithluv.dev` a `ptaspoly.rexwithluv.dev`.
