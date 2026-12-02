"""v2.0 renamed everything from the old internal name to PtasPoly: in public, in the code and in
the repository. What is left of the old name is a closed list of deliberate references (history,
the redirect from the old address, the migration guide, the «Casiña» theme's id)."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD = "casin" + "a"  # split so this file does not count itself

# files that talk about the old name on purpose, as a whole
ALLOWED_FILES = {
    "CHANGELOG.md",  # history: releases up to 1.12 were made under that name
    "docs/MIGRATION-2.0.md",  # how to move from the old name
    "scripts/migrate-to-ptaspoly.sh",  # does the move: reads the old namespace
    "deploy/k8s/ingress.yaml",  # the old address redirects to the new one
}
ALLOWED_DIRS = ("backend/tests/compat/saved/",)  # games saved by old releases, kept as they were
# lines that use the word for something else, or point at the history
ALLOWED_LINES = [
    re.compile(rf"['\"]{OLD}['\"]"),  # the id of the «Casiña» theme (no ñ in ids)
    re.compile(
        rf"skin='{OLD}'|theme\.{OLD}\b|^\s*{OLD}:|->\s*{OLD}\b|\b{OLD}\s*,\s*minimal"
    ),  # the theme, again
    re.compile(rf"{OLD}1234"),  # a password nobody may use
    re.compile(rf"\b{OLD}:\s*[\"'\[]"),  # the theme as a key of a map of themes
    re.compile(rf"rexwithluv\.dev/{OLD}|ruta antigua `/{OLD}`"),  # the old address, which redirects
    re.compile(r"v1\.x|v2\.0|«" + OLD + "»"),  # sentences about the move itself
]


def test_the_old_name_is_gone():
    files = subprocess.run(  # noqa: S603
        ["git", "ls-files"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    offenders = []
    for name in files:
        if (
            name in ALLOWED_FILES
            or name.startswith(ALLOWED_DIRS)
            or name.endswith((".png", ".jpg", ".woff2", ".ico"))
        ):
            continue
        try:
            text = (ROOT / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if OLD in line.lower() and not any(p.search(line) for p in ALLOWED_LINES):
                offenders.append(f"{name}:{n}: {line.strip()[:120]}")
    assert not offenders, "\n".join(offenders)
