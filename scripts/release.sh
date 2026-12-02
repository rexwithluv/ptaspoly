#!/usr/bin/env bash
# Pin the version deployed by `kubectl apply -k .` to the images of one commit.
#
#   scripts/release.sh              # the latest commit on origin/main (sha-xxxxxxx)
#   scripts/release.sh 5147d4a      # a specific commit (its images must exist: CI publishes
#                                   # ghcr.io/rexwithluv/ptaspoly-{backend,frontend}:sha-<7 chars>)
#   scripts/release.sh v1.2.0       # a published release (SemVer tag; images 1.2.0)
#
# It edits kustomization.yaml, checks that it still renders and commits the change.
# Then: git push && kubectl apply -k .
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if [[ $# -ge 1 && "$1" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]]; then
  git fetch -q origin tag "$1" 2>/dev/null || true
  git rev-parse -q --verify "refs/tags/$1" >/dev/null || { echo "No tag $1 (create it first, docs/DEPLOY.md, 5)" >&2; exit 1; }
  sha=$(git rev-parse --short=7 "$1^{commit}")
  tag="${BASH_REMATCH[1]}"
elif [[ $# -ge 1 ]]; then
  sha=$(git rev-parse --short=7 "$1^{commit}")
  tag="sha-$sha"
else
  git fetch -q origin main
  sha=$(git rev-parse --short=7 origin/main)
  tag="sha-$sha"
fi
current=$(sed -n 's/^ *newTag: *//p' kustomization.yaml | sort -u)
if [[ "$current" == "$tag" ]]; then
  echo "kustomization.yaml already deploys $tag"
  exit 0
fi

# both images (backend and frontend) always move together
sed -i.bak -E "s/^( *newTag:).*/\1 $tag/" kustomization.yaml && rm kustomization.yaml.bak
# check it still renders (with your deploy/instance.env if there is one, else the example)
if command -v kubectl >/dev/null; then
  if [[ -f deploy/instance.env ]]; then
    kubectl kustomize . >/dev/null
  else
    cp deploy/instance.env.example deploy/instance.env
    kubectl kustomize . >/dev/null || { rm deploy/instance.env; exit 1; }
    rm deploy/instance.env
  fi
fi
git add kustomization.yaml
git commit -q -m "Release $tag" -m "Deploys the images built from $(git log -1 --format='%h %s' "$sha")"
echo "kustomization.yaml now deploys $tag (was: ${current//$'\n'/, })"
echo "Next: git push && kubectl apply -k ."
