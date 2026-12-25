#!/bin/sh
# Sends the newest nightly copy, encrypted, to a storage outside the server (docs/DEPLOY.md, section 6).
# Runs in the restic image, in the CronJob "backup", after the copy is made. Off until its settings exist.
set -eu
if [ -z "${RESTIC_REPOSITORY:-}" ]; then echo "no storage outside the server configured"; exit 0; fi
[ -n "${RESTIC_PASSWORD:-}" ] || { echo "PTASPOLY_OFFSITE_PASSWORD is missing: nothing is sent without encryption"; exit 1; }
dir="${BACKUP_DIR:-/backups}"
newest=$(ls -1t "$dir"/ptaspoly-*.sql.gz | head -n 1)
# the first time there is no repository yet (exit code 10)
code=0; restic cat config > /dev/null 2>&1 || code=$?
if [ "$code" -eq 10 ]; then restic init; elif [ "$code" -ne 0 ]; then restic cat config > /dev/null; fi
restic unlock > /dev/null  # only what a run that was cut short left behind
restic backup --host ptaspoly --tag nightly "$newest"
restic forget --host ptaspoly --group-by host --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
restic check
