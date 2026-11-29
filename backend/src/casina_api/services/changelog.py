"""What's new (issue #62): the released versions of CHANGELOG.md, as players read them.

CHANGELOG.md ships inside the backend image next to config/ (it is the same file the release
notes come from). Each ``## [vX.Y.Z] — date`` section is one version. Notes meant for whoever
runs the server (paragraphs starting with ``**Al desplegar`` and the code blocks that follow
them, and the ``### Para quien administra`` sections) are left out: players only see what
changed for them.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from ..settings import get_settings

HEADING = re.compile(r"^## \[v(\d+)\.(\d+)\.(\d+)\](?:\s*[—-]\s*(.+))?\s*$")
RELEASE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def parse_version(text: str | None) -> tuple[int, int, int] | None:
    """(1, 2, 0) for "v1.2.0" or "1.2.0"; None for dev builds (``dev``, ``sha-1234abc``)."""
    m = RELEASE.match((text or "").strip())
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def _for_players(body: str) -> str:
    """Drop what is only for whoever runs the server: the ``**Al desplegar`` note (up to the next
    ``###`` heading, code blocks included) and the ``### Para quien administra`` section; also
    the link definitions at the end of the file."""
    out: list[str] = []
    skipping = False
    for line in body.splitlines():
        if line.startswith("**Al desplegar") or line.strip().lower() == "### para quien administra":
            skipping = True
        elif line.startswith("### ") or line.startswith("## "):
            skipping = False
        if skipping or re.match(r"^\[[^\]]+\]: https?://", line):
            continue
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


@lru_cache(maxsize=4)
def _read(path: str, mtime: float) -> list[dict]:
    versions: list[dict] = []
    current: dict | None = None
    lines: list[str] = []

    def close():
        if current is not None:
            current["markdown"] = _for_players("\n".join(lines))
            versions.append(current)

    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            close()
            m = HEADING.match(line)
            current = {"version": f"v{m[1]}.{m[2]}.{m[3]}", "date": (m[4] or "").strip() or None} if m else None
            lines = []
        elif current is not None:
            lines.append(line)
    close()
    versions.sort(key=lambda v: parse_version(v["version"]), reverse=True)
    return versions


def released_versions() -> list[dict]:
    """Every released version, newest first: ``{"version", "date", "markdown"}``."""
    s = get_settings()
    path = s.changelog_path or s.config_dir.parent / "CHANGELOG.md"
    if not path.is_file():
        return []
    return _read(str(path), path.stat().st_mtime)


def unseen(last_seen: str | None) -> list[dict]:
    """The versions up to the running one that this player has not been told about.

    Nothing on dev builds. A player who never saw any (accounts from before this feature)
    hears about the running version only, not the whole history.
    """
    running = parse_version(get_settings().version)
    if running is None:
        return []
    seen = parse_version(last_seen)
    out = []
    for v in released_versions():
        number = parse_version(v["version"])
        if number is None or number > running:
            continue
        if seen is None:
            return [v] if number == running else []
        if number > seen:
            out.append(v)
    return out
