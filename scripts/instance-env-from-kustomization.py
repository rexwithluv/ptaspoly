#!/usr/bin/env python3
"""One-off migration (issue #43): copy your instance settings out of an old kustomization.yaml.

Before #43, your SMTP, contacts, URL… were edited inside kustomization.yaml, so every
`git pull` collided with them. Now they live in deploy/instance.env (ignored by git).
Run this ONCE, from the repository root, BEFORE `git pull`:

    git fetch origin
    git show origin/main:scripts/instance-env-from-kustomization.py | python3 - kustomization.yaml
    git checkout -- kustomization.yaml      # your values are now in deploy/instance.env
    git pull

Only uses the standard library. Never overwrites an existing deploy/instance.env.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# project-wide values that stay in kustomization.yaml
PROJECT_KEYS = {"PTASPOLY_COOKIE_SECURE", "PTASPOLY_LOG_FORMAT"}


def main() -> int:
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "kustomization.yaml")
    target = Path("deploy/instance.env")
    if target.exists():
        print(f"{target} already exists; nothing to do.")
        return 0
    lines = source.read_text(encoding="utf-8").splitlines()
    values: list[str] = []
    in_env = False
    for line in lines:
        if re.match(r"\s*-\s*name:\s*ptaspoly-env\s*$", line):
            in_env = True
            continue
        if in_env and re.match(r"\s*-\s*name:\s*", line):
            break  # next generator
        match = re.match(r"\s*-\s*(PTASPOLY_[A-Z0-9_]+)=(.*)$", line) if in_env else None
        if match and match.group(1) not in PROJECT_KEYS:
            values.append(f"{match.group(1)}={match.group(2).strip()}")
    if not values:
        print(f"No ptaspoly-env literals found in {source}. Copy deploy/instance.env.example by hand instead.")
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    header = "# Settings of this instance, migrated from kustomization.yaml (issue #43). Not in git.\n"
    target.write_text(header + "\n".join(values) + "\n", encoding="utf-8")
    print(f"Wrote {len(values)} settings to {target}:")
    for v in values:
        print("  " + v.split("=", 1)[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
