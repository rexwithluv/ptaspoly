#!/bin/bash
# Database copy into the backups volume. usage: backup.sh <prefix> <copies to keep>
# Runs in the mariadb image: nightly (CronJob "backup", prefix "ptaspoly") and before every
# release starts (backend init container "backup", prefix "pre-release").
set -euo pipefail
prefix="$1"; keep="$2"
dir="${BACKUP_DIR:-/backups}"
name="$dir/${prefix}-$(date -u +%Y%m%d-%H%M%S).sql.gz"
trap 'rm -f "$name.part"' EXIT
# MYSQL_PWD keeps the password out of the process list
# --hex-blob: the chat pictures (#253) are binary; as hex they load back byte for byte
# the boards' soundtracks stay out (their tables come empty): up to 150 MB that would be repeated in every
# copy and fill the volume. After loading a copy the boards play the game's music until they are uploaded again
mariadb-dump -h "$DB_HOST" -u "$DB_USER" --single-transaction --quick --routines \
  --no-tablespaces --hex-blob --default-character-set=utf8mb4 \
  --ignore-table-data="$DB_NAME.soundtrack_chunks" --ignore-table-data="$DB_NAME.soundtrack_tracks" "$DB_NAME" | gzip -9 > "$name.part"
# a dump that did not finish has no trailer: keep the previous copies and fail loudly
gzip -dc "$name.part" | tail -n 1 | grep -q "Dump completed"
mv "$name.part" "$name"
echo "saved $name ($(du -h "$name" | cut -f1))"
find "$dir" -maxdepth 1 -name "${prefix}-*.sql.gz" -printf '%T@ %p\n' | sort -rn | tail -n +"$((keep + 1))" | cut -d' ' -f2- | xargs -r rm -v --
