"""The frontend tests turn real engine events into sentences (frontend/src/lib/fixtures/events.json).

Every kind of event the engine can emit must be in that fixture, so a new kind cannot reach the
game history untranslated. If this fails: cd backend && python scripts/dump_events.py
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_fixture_has_every_event_kind_the_engine_emits():
    source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "backend/src/ptaspoly_engine").glob("*.py"))
    emitted = set(re.findall(r'emit\(\s*"([a-z_]+)"', source))
    fixture = json.loads((ROOT / "frontend/src/lib/fixtures/events.json").read_text(encoding="utf-8"))
    present = {e["kind"] for e in fixture}
    assert emitted, "no emit() calls found: has the engine changed shape?"
    missing = emitted - present
    assert not missing, f"run scripts/dump_events.py: no example of {sorted(missing)}"
