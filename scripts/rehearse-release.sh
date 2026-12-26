#!/usr/bin/env bash
# Rehearse a big release on this computer, from the published version to this working copy.
#
#   scripts/rehearse-release.sh 2.54.1     # the version players have now
#
# 1. The published images play real games, some half-way, on their own MariaDB.
# 2. Same steps as the deployment: copy, rehearsal on the copy, migrations, check-games.
# 3. Every game must look the same through the API of the new version (new fields are listed).
# 4. The new version plays on and creates games of its own.
# 5. Back to the published version with that same database: it must load and play everything.
#
# Needs docker and backend/.venv. Takes about two minutes and removes what it started.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
old="${1:?usage: rehearse-release.sh <published version, e.g. 2.54.1>}"
image="ghcr.io/rexwithluv/ptaspoly-backend:${old#v}"
name="ptaspoly-rehearsal-$$"
export WORK; WORK=$(mktemp -d)
export PTASPOLY_PUBLIC_URL=http://localhost:8108 PTASPOLY_COOKIE_SECURE=false PTASPOLY_SMTP_HOST='' \
  PTASPOLY_WORKER_POLL_SECONDS=0.2 PTASPOLY_CONFIG_DIR="$PWD/config"
new_pid=""
# shellcheck disable=SC2329
cleanup() {
  [[ -z "$new_pid" ]] || kill "$new_pid" 2>/dev/null || true
  docker rm -f "$name-db" "$name-api" "$name-worker" >/dev/null 2>&1 || true
  docker network rm "$name" >/dev/null 2>&1 || true
  rm -rf "$WORK" 2>/dev/null || true
}
trap cleanup EXIT
say() { printf '\n== %s\n' "$*"; }
py() { (cd backend && .venv/bin/python "$@"); }
published() {  # <docker run options> -- <command>
  local opts=(); while [[ "$1" != "--" ]]; do opts+=("$1"); shift; done; shift
  docker run "${opts[@]}" --network "$name" -e PTASPOLY_PUBLIC_URL -e PTASPOLY_COOKIE_SECURE -e PTASPOLY_SMTP_HOST \
    -e PTASPOLY_WORKER_POLL_SECONDS \
    -e "PTASPOLY_DATABASE_URL=mysql+pymysql://ptaspoly:local-pw@$name-db:3306/ptaspoly?charset=utf8mb4" "$image" "$@"
}
dbtool() {  # <password> <script> <arguments>: like the init containers of deploy/k8s/backend.yaml
  local pw="$1"; shift
  docker run --rm --network "$name" -e DB_HOST="$name-db" -e DB_NAME=ptaspoly -e DB_USER=ptaspoly -e MYSQL_PWD="$pw" \
    -v "$WORK/backups:/backups" -v "$PWD/deploy/scripts:/scripts:ro" mariadb:11.4 bash "/scripts/$1" "${@:2}"
}
wait_for() { for _ in $(seq 60); do curl -sf --noproxy '*' -o /dev/null "$1/api/healthz" && return; sleep 0.5; done; echo "$1 does not answer" >&2; exit 1; }

say "$old plays"
mkdir -m 777 "$WORK/backups"
docker network create "$name" >/dev/null
docker run -d --name "$name-db" --network "$name" -p 127.0.0.1::3306 -e MARIADB_DATABASE=ptaspoly -e MARIADB_USER=ptaspoly \
  -e MARIADB_PASSWORD=local-pw -e MARIADB_ROOT_PASSWORD=local-root mariadb:11.4 >/dev/null
for _ in $(seq 60); do docker exec "$name-db" mariadb -h 127.0.0.1 -uptaspoly -plocal-pw ptaspoly -e 'select 1' >/dev/null 2>&1 && break; sleep 0.5; done
port=$(docker port "$name-db" 3306 | head -1 | sed 's/.*://')
published --rm -- alembic upgrade head >/dev/null 2>&1
published -d --name "$name-api" -p 127.0.0.1:8108:8000 -- uvicorn ptaspoly_api.main:app --host 0.0.0.0 --port 8000 >/dev/null
published -d --name "$name-worker" -- python -m ptaspoly_api.worker >/dev/null
wait_for http://127.0.0.1:8108
code=$(docker exec "$name-api" python -m ptaspoly_api.cli create-invite --uses 3 | sed -n 's/^Code: //p')
py scripts/play_published.py http://127.0.0.1:8108 play "$code"
docker stop -t 5 "$name-worker" >/dev/null
py scripts/play_published.py http://127.0.0.1:8108 look before.json
docker stop -t 5 "$name-api" >/dev/null

say "the deployment: copy, rehearsal and migrations"
dbtool local-pw backup.sh pre-release 5
dbtool local-root rehearsal.sh load
(export DB_HOST=127.0.0.1 DB_PORT="$port" MARIADB_ROOT_PASSWORD=local-root; py -m ptaspoly_api.cli rehearse 2>&1 | grep -E 'Running|rehearsal|games')
dbtool local-root rehearsal.sh drop
export PTASPOLY_DATABASE_URL="mysql+pymysql://ptaspoly:local-pw@127.0.0.1:$port/ptaspoly?charset=utf8mb4"
(cd backend && .venv/bin/alembic upgrade head 2>/dev/null && .venv/bin/alembic check 2>/dev/null | tail -1)
py -m ptaspoly_api.cli check-games

say "the new version, on the same games"
(cd backend && exec .venv/bin/uvicorn --factory ptaspoly_api.main:create_app --port 8109 >"$WORK/api.log" 2>&1) & new_pid=$!
wait_for http://127.0.0.1:8109
py scripts/play_published.py http://127.0.0.1:8109 look after.json
py - <<'P'
import json, os, pathlib, sys
a, b = (json.loads((pathlib.Path(os.environ["WORK"]) / f).read_text()) for f in ("before.json", "after.json"))
new, changed = set(), set()
def walk(path, x, y):
    if isinstance(x, dict) and isinstance(y, dict):
        new.update(f"{path}.{k}" for k in y.keys() - x.keys())
        for k in x:
            walk(f"{path}.{k}", x[k], y.get(k, "(gone)"))
    elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
        for i, j in zip(x, y):
            walk(path + "[]", i, j)
    elif x != y:
        changed.add(f"{path}: {str(x)[:80]} -> {str(y)[:80]}")
for game in a:
    walk("", a[game], b[game])
print("new fields:", ", ".join(sorted(new)) or "none")
if changed:
    sys.exit("CHANGED for games under way:\n  " + "\n  ".join(sorted(changed)))
print("OK: every game looks the same")
P
py scripts/play_published.py http://127.0.0.1:8109 new
(cd backend && timeout 20 .venv/bin/python -m ptaspoly_api.worker >"$WORK/worker.log" 2>&1) || true
if grep -E 'ERROR|Traceback' "$WORK/api.log" "$WORK/worker.log"; then exit 1; fi
py -m ptaspoly_api.cli check-games
kill "$new_pid"; new_pid=""

say "back to $old, with the database of the new version"
published --rm -- python -m ptaspoly_api.cli check-games
docker start "$name-api" "$name-worker" >/dev/null; wait_for http://127.0.0.1:8108; sleep 5
py scripts/play_published.py http://127.0.0.1:8108 look back.json
if docker logs "$name-worker" 2>&1 | grep -E 'ERROR|Traceback'; then exit 1; fi
say "REHEARSAL GOOD: $old → this copy → $old"
