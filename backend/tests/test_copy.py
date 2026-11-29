"""Copy rules that apply to the whole app."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_pesetas_are_always_abbreviated_ptas():
    """Issue #49: never "pta", "Pts" or "₧" (frontend/src/lib/money.ts formats amounts)."""
    wrong = re.compile(r"\d\s?pta\b|\bpta\s|Pts\b|₧")
    offenders = []
    for path in [*(ROOT / "frontend" / "src").rglob("*.ts"), *(ROOT / "frontend" / "src").rglob("*.svelte"),
                 *(ROOT / "frontend" / "src").rglob("*.css"), *(ROOT / "backend" / "src").rglob("*.json")]:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if wrong.search(line):
                offenders.append(f"{path.relative_to(ROOT)}:{n}: {line.strip()}")
    assert not offenders, "\n".join(offenders)
