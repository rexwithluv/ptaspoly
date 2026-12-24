"""The migrations are one chain: no revision twice (Alembic only warns, and then fails when deploying)."""

import re
from collections import Counter
from pathlib import Path

VERSIONS = Path(__file__).parents[1] / "alembic" / "versions"


def test_one_chain_without_repeated_revisions():
    texts = [p.read_text(encoding="utf-8") for p in VERSIONS.glob("*.py")]
    ids = [re.search(r"^revision\b.*?= *['\"](\w+)", t, re.M).group(1) for t in texts]
    downs = [m.group(1) for t in texts if (m := re.search(r"^down_revision\b.*?= *['\"](\w+)", t, re.M))]
    assert [i for i, n in Counter(ids).items() if n > 1] == []
    assert [i for i, n in Counter(downs).items() if n > 1] == []  # nobody branches off
    assert len(set(ids) - set(downs)) == 1 and set(downs) <= set(ids)
