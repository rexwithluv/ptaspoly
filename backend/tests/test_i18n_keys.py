"""Every text the backend sends (push, e-mail, names) exists in Spanish and Galician."""

import json
import re
from pathlib import Path

from ptaspoly_api.notifications.dispatcher import ACCOUNT_KINDS, ADMIN_KINDS, GAME_KINDS
from ptaspoly_api.services.comeback import VARIANTS

SRC = Path(__file__).resolve().parents[1] / "src" / "ptaspoly_api"
DICTS = {lang: json.loads((SRC / "i18n" / f"{lang}.json").read_text()) for lang in ("es", "gl")}


def test_same_keys_in_both_languages():
    assert set(DICTS["es"]) == set(DICTS["gl"])
    for lang, d in DICTS.items():
        assert all(isinstance(v, str) and v.strip() for v in d.values()), lang


def test_literal_keys_exist():
    used = set()
    for path in SRC.rglob("*.py"):
        used |= set(re.findall(r"\bt\(\s*\w+,\s*\"([a-z0-9_.]+)\"", path.read_text()))
    assert len(used) >= 5  # the scan really finds the calls
    assert sorted(used - set(DICTS["es"])) == []


def test_every_notification_kind_has_its_texts():
    keys = set(DICTS["es"])
    for kind in GAME_KINDS:
        variants = [f"trade_result.{r}" for r in ("accepted", "rejected", "expired")] if kind == "trade_result" else [kind]
        variants += ["trade_offer.counter"] if kind == "trade_offer" else []
        if kind in VARIANTS:
            variants = [f"{kind}.{n}" for n in range(1, VARIANTS[kind] + 1)]
        for v in variants:
            assert {f"{v}.title", f"{v}.body"} <= keys, v
        assert f"{kind}.button" in keys, kind
    assert {"test.title", "test.body"} <= keys
    for kind in ACCOUNT_KINDS:
        assert {f"{kind}.subject", f"{kind}.title", f"{kind}.body", f"{kind}.button", f"{kind}.note"} <= keys, kind
    for kind in ADMIN_KINDS:
        assert {f"{kind}.title", f"{kind}.body", f"{kind}.button"} <= keys, kind


def test_placeholders_match_between_languages():
    for key, es in DICTS["es"].items():
        assert set(re.findall(r"\{(\w+)\}", es)) == set(re.findall(r"\{(\w+)\}", DICTS["gl"][key])), key


def test_no_emoji_in_texts_or_content():
    """#105: no emoji in push/e-mail texts or in config (help, legal texts, boards, cards)."""
    emoji = re.compile("[\U0001F300-\U0001FAFF☀-⛿✀-➿⬀-⯿⏩-⏺✅✨]")
    allowed = set("✓→↑⇄⋮")
    bad = [f"{lang}:{k}" for lang, d in DICTS.items() for k, v in d.items() if any(emoji.match(c) and c not in allowed for c in v)]
    config = Path(__file__).resolve().parents[2] / "config"
    for path in config.rglob("*"):
        if path.suffix in (".md", ".yaml", ".yml"):
            text = path.read_text()
            bad += [f"{path.name}:{c}" for c in set(text) if emoji.match(c) and c not in allowed]
    assert bad == []
