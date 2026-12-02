#!/bin/bash
# Rehearse a release on a copy of the real data before touching it (issue #32).
#   rehearsal.sh load   # (re)create ptaspoly_rehearsal from the newest pre-release copy
#   rehearsal.sh drop   # remove it
# Between the two, the backend image runs `ptaspoly_api.cli rehearse` (migrations + check-games)
# against ptaspoly_rehearsal. Runs in the mariadb image as root (MYSQL_PWD = root password):
# only root may create another database. Without that password the rehearsal is skipped.
set -euo pipefail
action="${1:?usage: rehearsal.sh load|drop}"
dir="${BACKUP_DIR:-/backups}"
db="${REHEARSAL_DB:-ptaspoly_rehearsal}"
if [[ -z "${MYSQL_PWD:-}" ]]; then
  echo "rehearsal skipped: no MariaDB root password (MARIADB_ROOT_PASSWORD) in ptaspoly-secrets"
  exit 0
fi
sql() { mariadb -h "$DB_HOST" -u root "$@"; }
sql -e "DROP DATABASE IF EXISTS \`$db\`"
if [[ "$action" == "drop" ]]; then
  echo "dropped $db"
  exit 0
fi
copy=$(find "$dir" -maxdepth 1 -name 'pre-release-*.sql.gz' -printf '%T@ %p\n' | sort -rn | head -1 | cut -d' ' -f2-)
[[ -n "$copy" ]] || { echo "no pre-release copy in $dir"; exit 1; }
sql -e "CREATE DATABASE \`$db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
gzip -dc "$copy" | sql "$db"
echo "loaded $copy into $db"
