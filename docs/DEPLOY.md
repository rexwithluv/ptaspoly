# Despliegue en K3s (rexwithluv.dev/casina)

Todo va en el namespace `casina`. No se toca nada de las demás apps: el Ingress solo reclama las rutas `/casina…` de `rexwithluv.dev` y `www.rexwithluv.dev`.

## 0. Requisitos y comprobaciones

1. **Que nada use ya `/casina`.** Abre `https://rexwithluv.dev/casina`: ahora mismo debería darte el 404 de la web principal.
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

- `ghcr.io/rexwithluv/casina-backend:{latest, sha-xxxxxxx}`
- `ghcr.io/rexwithluv/casina-frontend:{latest, sha-xxxxxxx}`

Por defecto los paquetes de GHCR son **privados**. Hay dos opciones:

- **Hacerlos públicos.** En GitHub: tu perfil → Packages → `casina-backend` → Package settings → Change visibility. Repite con `casina-frontend`.
- **Mantenerlos privados** y crear un `imagePullSecret` con un token con permiso `read:packages`:

  ```bash
  kubectl -n casina create secret docker-registry ghcr --docker-server=ghcr.io --docker-username=rexwithluv --docker-password=<TOKEN>
  ```

  Después añade `imagePullSecrets: [{ name: ghcr }]` a los tres Deployments, o con un parche en `kustomization.yaml`.

## 2. Secretos (una sola vez)

```bash
kubectl create namespace casina
```

```bash
cp deploy/k8s/secret.example.env secret.env
```

Edita `secret.env`:

- `MARIADB_PASSWORD` y `MARIADB_ROOT_PASSWORD`: usa solo letras y números, porque van dentro de una URL. Puedes generarlas así:

  ```bash
  openssl rand -hex 24
  ```

- `CASINA_VAPID_PUBLIC_KEY` y `CASINA_VAPID_PRIVATE_KEY`: genéralas con el script de abajo y **guárdalas bien**. Si cambian, todas las suscripciones push dejan de valer.

  ```bash
  python3 scripts/generate_vapid_keys.py
  ```

- `CASINA_SMTP_USER` y `CASINA_SMTP_PASSWORD`: las credenciales de tu proveedor SMTP. Opciones gratuitas: Gmail con una contraseña de aplicación, o Brevo.

Crea el Secret y borra el fichero local:

```bash
kubectl -n casina create secret generic casina-secrets --from-env-file=secret.env
```

```bash
shred -u secret.env
```

`secret.env` está en `.gitignore`; no lo subas nunca.

## 3. Configuración no secreta

Edita el bloque `casina-env` de `kustomization.yaml`:

- `CASINA_VAPID_SUBJECT`: tu email, por ejemplo `mailto:tu@correo.com`.
- `CASINA_SMTP_HOST`, `CASINA_SMTP_PORT`, `CASINA_SMTP_FROM`.
- `CASINA_PRIVACY_CONTACT` y `CASINA_DATA_CONTROLLER`: aparecen en la política de privacidad.

## 4. Desplegar

Desde la raíz del repo:

```bash
kubectl apply -k .
```

```bash
kubectl -n casina get pods -w
```

Cuando todo esté en `Running`, crea tu invitación de administradora:

```bash
kubectl -n casina exec deploy/backend -- python -m casina_api.cli create-invite --admin
```

Abre el enlace que imprime, regístrate y desde tu perfil invita a tus amigas.

## 4 bis. Usar una MariaDB externa

Si ya tienes una MariaDB, puedes prescindir del StatefulSet:

1. Crea la base de datos y el usuario en ella. Usa una contraseña de letras y números y ponla en el Secret como `MARIADB_PASSWORD`.
2. En `kustomization.yaml`, cambia `CASINA_DB_HOST`, `CASINA_DB_NAME` y `CASINA_DB_USER`.
3. Quita `deploy/k8s/mariadb.yaml` de `resources` y la NetworkPolicy `mariadb-clients` de `deploy/k8s/networkpolicies.yaml`.
4. Si la base de datos está fuera del clúster, comprueba que el VPS puede llegar a ella.

## 5. Actualizar

- **Rápido:** con `newTag: latest`, reinicia los Deployments después de que el CI publique.

  ```bash
  kubectl -n casina rollout restart deploy/backend deploy/worker deploy/frontend
  ```

- **Reproducible (recomendado):** fija en `kustomization.yaml` el tag `sha-xxxxxxx` del commit y vuelve a aplicar:

  ```bash
  kubectl apply -k .
  ```

Las migraciones de base de datos se ejecutan solas en el initContainer `migrate` del backend. Por ejemplo, al pasar de la fase 1 a la 2 se crean las tablas de intercambios y subastas, y las partidas en curso siguen funcionando.

## 6. Copias de seguridad

Haz una copia de MariaDB antes de cada actualización y, por ejemplo, cada noche:

```bash
kubectl -n casina exec mariadb-0 -- sh -c 'mariadb-dump -uroot -p"$MARIADB_ROOT_PASSWORD" --single-transaction casina' | gzip > casina-$(date +%F).sql.gz
```

El PVC usa `local-path`: los datos viven en el disco del nodo (`/var/lib/rancher/k3s/storage/…`). Si borras el namespace, se borran los datos.

## 7. Recursos

| Pod | requests | limits |
|---|---|---|
| backend | 50m / 128Mi | 500m / 256Mi |
| worker | 20m / 96Mi | 300m / 192Mi |
| frontend | 10m / 16Mi | 100m / 64Mi |
| mariadb | 50m / 192Mi | — / 512Mi |

## 8. Problemas frecuentes

- **`ImagePullBackOff`:** los paquetes de GHCR son privados (ver el paso 1).
- **Error 502 o timeout desde fuera:** comprueba la NetworkPolicy `allow-traefik` (paso 0.2). Para descartarla, bórrala temporalmente:

  ```bash
  kubectl -n casina delete networkpolicy allow-traefik
  ```

- **El backend no arranca y en el log de `migrate` aparece "Access denied":** las contraseñas del Secret no coinciden con las de una base de datos ya creada. Las variables de MariaDB solo se aplican la primera vez que arranca con el volumen vacío.

  ```bash
  kubectl -n casina logs deploy/backend -c migrate
  ```

- **No llegan avisos push:** revisa los logs del worker y que las claves VAPID estén en el Secret. En iPhone, la app tiene que estar añadida a la pantalla de inicio.

  ```bash
  kubectl -n casina logs deploy/worker
  ```

- **Sesiones distintas con y sin `www`:** no debería pasar. El Ingress `casina-www` redirige `www.rexwithluv.dev/casina` a `rexwithluv.dev/casina`.
