#!/usr/bin/env bash
# Go back to the version deployed before the current one.
#
#   scripts/rollback.sh               # previous images; the database stays as it is
#   scripts/rollback.sh --with-data   # also restore the database to the copy taken just
#                                     # before the current version started (pre-release-*)
#   scripts/rollback.sh --with-data --file pre-release-20261128-170406.sql.gz
#
# Migrations only ever add tables/columns, so the previous images work on the current
# database: --with-data is only needed when the data itself went wrong.
# Restoring loses whatever was played since that copy was taken: it asks before doing it.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
NS=ptaspoly
with_data=false
file=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-data) with_data=true ;;
    --file) file="$2"; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

current=$(sed -n 's/^ *newTag: *//p' kustomization.yaml | head -1)
# the newTag the kustomization had before it last changed
previous=""
mapfile -t commits < <(git log --format=%H -- kustomization.yaml)
for c in "${commits[@]}"; do
  t=$(git show "$c^:kustomization.yaml" 2>/dev/null | sed -n 's/^ *newTag: *//p' | head -1 || true)
  if [[ -n "$t" && "$t" != "$current" ]]; then previous="$t"; break; fi
done
if [[ -z "$previous" ]]; then
  echo "No previous version found in the history of kustomization.yaml" >&2
  exit 1
fi
echo "Current version:  $current"
echo "Roll back to:     $previous"

if $with_data; then
  echo
  echo "The database will be restored from ${file:-the latest pre-release copy}."
  echo "Everything played since that copy was taken will be LOST."
  read -r -p "Type 'restaurar' to continue: " answer
  [[ "$answer" == "restaurar" ]] || { echo "Cancelled."; exit 1; }

  echo "Stopping backend and worker…"
  kubectl -n "$NS" scale deploy/backend deploy/worker --replicas=0
  kubectl -n "$NS" wait --for=delete pod -l 'app.kubernetes.io/name in (backend,worker)' --timeout=120s || true

  envcm=$(kubectl -n "$NS" get deploy backend -o jsonpath='{.spec.template.spec.containers[0].envFrom[0].configMapRef.name}')
  job="restore-$(date +%s)"
  sed -e "s/__JOB__/$job/" -e "s/__ENV__/$envcm/" -e "s/__FILE__/${file}/" deploy/restore-job.yaml | kubectl -n "$NS" apply -f -
  echo "Restoring (job $job)…"
  if ! kubectl -n "$NS" wait --for=condition=complete "job/$job" --timeout=600s; then
    kubectl -n "$NS" logs "job/$job" || true
    echo "Restore FAILED. Backend and worker are stopped; fix the problem or run 'kubectl apply -k .' to start them again." >&2
    exit 1
  fi
  kubectl -n "$NS" logs "job/$job"
fi

sed -i.bak -E "s/^( *newTag:).*/\1 $previous/" kustomization.yaml && rm kustomization.yaml.bak
git add kustomization.yaml
git commit -q -m "Roll back to $previous" -m "From $current$($with_data && echo ', database restored from the pre-release copy')"
kubectl apply -k .
echo
echo "Rolled back to $previous. Watch it start: kubectl -n $NS get pods -w"
echo "Remember to git push the rollback commit."
