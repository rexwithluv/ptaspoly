#!/usr/bin/env bash
# Move an instance from v1.x (namespace "casina", rexwithluv.dev/casina) to v2.0 (namespace
# "ptaspoly", ptaspoly.rexwithluv.dev). Step by step guide: docs/MIGRATION-2.0.md.
#
#   scripts/migrate-to-ptaspoly.sh --check      # only checks and says what it would do
#   scripts/migrate-to-ptaspoly.sh              # the move (a few minutes without the app)
#   scripts/migrate-to-ptaspoly.sh --rollback   # back to the old namespace, as it was
#   scripts/migrate-to-ptaspoly.sh --cleanup    # a week later: delete the old namespace
#
# Run it from the repository (v2.0 checked out) on the machine where `kubectl apply -k .` works.
# Optional, for the new SMTP (Brevo): export BREVO_SMTP_USER=... BREVO_SMTP_KEY=... before running,
# or it asks for them (leave them empty to keep the SMTP user and password you had).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

OLD_NS=casina
NEW_NS=ptaspoly
NEW_URL=https://ptaspoly.rexwithluv.dev
WORK=migration
mode=${1:-run}

say() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
fail() { echo "ERROR: $*" >&2; exit 1; }
ask() {
  read -r -p "$1 [s/N] " answer
  [[ "$answer" =~ ^[sSyY]$ ]] || fail "stopped: nothing else was changed"
}

check() {
  say "Checks"
  command -v kubectl >/dev/null || fail "kubectl not found"
  kubectl get namespace "$OLD_NS" >/dev/null 2>&1 || fail "namespace $OLD_NS not found (already moved?)"
  kubectl -n "$OLD_NS" get secret "$OLD_NS-secrets" >/dev/null || fail "secret $OLD_NS-secrets not found"
  [[ -f deploy/instance.env ]] || fail "deploy/instance.env not found (copy it from the old checkout)"
  grep -q '^namespace: ptaspoly' kustomization.yaml || fail "this checkout is not v2.0 (kustomization.yaml)"
  grep -Eq '^ *newTag: *2\.' kustomization.yaml \
    || fail "kustomization.yaml does not deploy a 2.x release yet: wait for the pinned release and git pull"
  if getent hosts ptaspoly.rexwithluv.dev >/dev/null; then
    echo "DNS: ptaspoly.rexwithluv.dev resolves"
  else
    fail "DNS: ptaspoly.rexwithluv.dev does not resolve yet (docs/MIGRATION-2.0.md, 1)"
  fi
  if kubectl get namespace "$NEW_NS" >/dev/null 2>&1; then
    echo "note: namespace $NEW_NS already exists (a previous attempt?); the move reuses it"
  fi
  echo "Old database: $(old_db)"
  echo "OK. The move will:"
  echo "  1. back up the database in $OLD_NS (Job from the nightly CronJob)"
  echo "  2. stop the app in $OLD_NS (backend, worker, frontend) and its nightly backup"
  echo "  3. dump the database to $WORK/"
  echo "  4. create $NEW_NS-secrets with the same values (renamed to PTASPOLY_*; same VAPID keys)"
  echo "  5. rename deploy/instance.env to the v2.0 names (a copy stays as instance.env.v1)"
  echo "  6. remove the old Ingresses (saved to $WORK/) and kubectl apply -k ."
  echo "  7. load the dump into the new database and start the app at $NEW_URL"
}

old_db() {
  local name
  name=$(sed -n 's/^\(CASINA\|PTASPOLY\)_DB_NAME=//p' deploy/instance.env | tail -1)
  echo "${name:-$OLD_NS}"
}

wait_for_job() {
  kubectl -n "$1" wait --for=condition=complete "job/$2" --timeout=10m
}

run() {
  check
  ask "Start the move? The app will be unavailable for a few minutes."
  mkdir -p "$WORK"
  chmod 700 "$WORK"
  local stamp db
  stamp=$(date +%Y%m%d-%H%M%S)
  db=$(old_db)

  say "1. Backup in $OLD_NS"
  kubectl -n "$OLD_NS" create job --from=cronjob/backup "before-v2-$stamp"
  wait_for_job "$OLD_NS" "before-v2-$stamp"

  say "2. Stop the old app"
  kubectl -n "$OLD_NS" scale deploy/backend deploy/worker deploy/frontend --replicas=0
  kubectl -n "$OLD_NS" patch cronjob backup -p '{"spec":{"suspend":true}}'
  kubectl -n "$OLD_NS" wait --for=delete pod -l app.kubernetes.io/name=backend --timeout=3m || true

  say "3. Dump of $db"
  kubectl -n "$OLD_NS" exec mariadb-0 -- sh -c \
    "mariadb-dump -uroot -p\"\$MARIADB_ROOT_PASSWORD\" --single-transaction --routines --triggers $db" \
    | gzip > "$WORK/$db-$stamp.sql.gz"
  [[ $(gzip -dc "$WORK/$db-$stamp.sql.gz" | head -c 100000 | grep -c 'CREATE TABLE') -gt 0 ]] || fail "the dump looks empty"
  echo "saved $WORK/$db-$stamp.sql.gz"

  say "4. Secrets for $NEW_NS"
  local smtp_user=${BREVO_SMTP_USER:-} smtp_key=${BREVO_SMTP_KEY:-}
  if [[ -z "$smtp_user" ]]; then read -r -p "Brevo SMTP user (empty: keep the old one): " smtp_user; fi
  if [[ -n "$smtp_user" && -z "$smtp_key" ]]; then read -r -s -p "Brevo SMTP key: " smtp_key; echo; fi
  local env_file="$WORK/secret.env"
  ( umask 077
    # shellcheck disable=SC2016  # a Go template, not shell
    kubectl -n "$OLD_NS" get secret "$OLD_NS-secrets" -o go-template \
      --template='{{range $k, $v := .data}}{{$k}}={{$v | base64decode}}{{"\n"}}{{end}}' \
      | sed 's/^CASINA_/PTASPOLY_/' > "$env_file"
    if [[ -n "$smtp_user" ]]; then
      sed -i '/^PTASPOLY_SMTP_USER=/d; /^PTASPOLY_SMTP_PASSWORD=/d' "$env_file"
      printf 'PTASPOLY_SMTP_USER=%s\nPTASPOLY_SMTP_PASSWORD=%s\n' "$smtp_user" "$smtp_key" >> "$env_file"
    fi )
  kubectl create namespace "$NEW_NS" --dry-run=client -o yaml | kubectl apply -f -
  kubectl -n "$NEW_NS" create secret generic "$NEW_NS-secrets" --from-env-file="$env_file" \
    --dry-run=client -o yaml | kubectl apply -f -
  rm -f "$env_file"

  say "5. deploy/instance.env with the v2.0 names"
  cp deploy/instance.env deploy/instance.env.v1
  sed -i "s/^CASINA_/PTASPOLY_/; s#^PTASPOLY_PUBLIC_URL=.*#PTASPOLY_PUBLIC_URL=$NEW_URL#" deploy/instance.env
  sed -i "s/^PTASPOLY_DB_NAME=$OLD_NS$/PTASPOLY_DB_NAME=$NEW_NS/; s/^PTASPOLY_DB_USER=$OLD_NS$/PTASPOLY_DB_USER=$NEW_NS/" deploy/instance.env
  grep -q '^PTASPOLY_SMTP_FROM=.*ptaspoly' deploy/instance.env \
    || echo "note: the sender is still the old one; edit PTASPOLY_SMTP_* in deploy/instance.env (docs/MIGRATION-2.0.md, 1)"

  say "6. Old Ingresses out, v2.0 in"
  kubectl -n "$OLD_NS" get ingress,middleware.traefik.io -o yaml > "$WORK/old-ingress-$stamp.yaml" 2>/dev/null \
    || kubectl -n "$OLD_NS" get ingress -o yaml > "$WORK/old-ingress-$stamp.yaml"
  kubectl -n "$OLD_NS" delete ingress --all
  kubectl apply -k .
  kubectl -n "$NEW_NS" scale deploy/backend deploy/worker --replicas=0
  kubectl -n "$NEW_NS" rollout status statefulset/mariadb --timeout=10m

  say "7. Load the data and start"
  kubectl -n "$NEW_NS" exec mariadb-0 -- sh -c \
    "mariadb -uroot -p\"\$MARIADB_ROOT_PASSWORD\" -e 'DROP DATABASE IF EXISTS $NEW_NS; CREATE DATABASE $NEW_NS CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci'"
  gzip -dc "$WORK/$db-$stamp.sql.gz" | kubectl -n "$NEW_NS" exec -i mariadb-0 -- sh -c \
    "mariadb -uroot -p\"\$MARIADB_ROOT_PASSWORD\" $NEW_NS"
  kubectl -n "$NEW_NS" scale deploy/backend deploy/worker --replicas=1
  kubectl -n "$NEW_NS" rollout status deploy/backend --timeout=10m
  kubectl -n "$NEW_NS" rollout status deploy/worker --timeout=5m
  kubectl -n "$NEW_NS" exec deploy/backend -c api -- python -m ptaspoly_api.cli check-games

  say "Done"
  echo "Open $NEW_URL and sign in. The old address redirects there."
  echo "The old namespace stays stopped as a safety net: --rollback goes back, --cleanup deletes it."
  echo "Keep $WORK/ (dump and old Ingresses) until then; it is not in git."
}

rollback() {
  local saved
  saved=$(find "$WORK" -name 'old-ingress-*.yaml' 2>/dev/null | sort | tail -1)
  [[ -n "$saved" ]] || fail "no saved Ingresses in $WORK/"
  ask "Go back to $OLD_NS (stops $NEW_NS; what was played in $NEW_NS since the move stays there only)?"
  kubectl -n "$NEW_NS" scale deploy/backend deploy/worker deploy/frontend --replicas=0 || true
  kubectl -n "$NEW_NS" delete ingress --all || true
  kubectl apply -f "$saved"
  kubectl -n "$OLD_NS" scale deploy/backend deploy/worker deploy/frontend --replicas=1
  kubectl -n "$OLD_NS" patch cronjob backup -p '{"spec":{"suspend":false}}'
  [[ -f deploy/instance.env.v1 ]] && cp deploy/instance.env.v1 deploy/instance.env
  echo "Back on the old address. To deploy v1.x again: git checkout v1.12.0 (or the last 1.x)."
}

cleanup() {
  kubectl get namespace "$OLD_NS" >/dev/null 2>&1 || fail "namespace $OLD_NS no longer exists"
  kubectl -n "$NEW_NS" get cronjob backup >/dev/null || fail "no backup CronJob in $NEW_NS: is v2.0 running?"
  echo "This deletes namespace $OLD_NS for good, with its database volume and its backups."
  read -r -p "Type the namespace name to confirm: " typed
  [[ "$typed" == "$OLD_NS" ]] || fail "not confirmed"
  kubectl delete namespace "$OLD_NS"
}

case "$mode" in
  --check) check ;;
  run) run ;;
  --rollback) rollback ;;
  --cleanup) cleanup ;;
  *) fail "unknown option $mode (use --check, --rollback, --cleanup or nothing)" ;;
esac
