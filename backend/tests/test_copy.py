"""Copy rules that apply to the whole app: what players read must be finished, public text."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend" / "src"
CONFIG = ROOT / "config"


def _files():
    yield from FRONTEND.rglob("*.ts")
    yield from FRONTEND.rglob("*.svelte")
    yield from FRONTEND.rglob("*.css")
    yield from (ROOT / "backend" / "src").rglob("*.json")
    yield from CONFIG.rglob("*.yaml")
    yield from CONFIG.rglob("*.md")


def _offenders(pattern: re.Pattern, files):
    out = []
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line):
                out.append(f"{path.relative_to(ROOT)}:{n}: {line.strip()}")
    return out


def test_pesetas_are_always_abbreviated_ptas():
    """Issue #49: an amount is "1.500 ptas" (frontend/src/lib/money.ts, ptas() in the backend):
    never "pta", "Pts", "₧" or "200 pesetas", in the app, the cards, the help or the e-mails."""
    wrong = re.compile(r"\d\s?pta\b|\bpta\s|Pts\b|₧|(\d|\}|\$\{[^}]*\})\s+pesetas\b")
    offenders = _offenders(wrong, _files())
    assert not offenders, "\n".join(offenders)


def test_no_internal_notes_in_published_texts():
    """Legal texts, help and cards are shown as they are: no drafting notes left in them."""
    notes = re.compile(r"(?i:plantilla|orientativ|revísal|revísao|adáptal|adáptao|lorem)|\bTODO\b|FIXME|XXX")
    offenders = _offenders(notes, [*CONFIG.rglob("*.md"), *CONFIG.rglob("*.yaml")])
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("locale", ["es", "gl"])
@pytest.mark.parametrize("document", ["privacy", "terms", "cookies"])
def test_legal_placeholders_are_all_filled(document, locale):
    """Every {placeholder} in a legal text is one the API fills in (routers/legal.py)."""
    from ptaspoly_api.routers.legal import _render
    from ptaspoly_api.settings import get_settings

    text = _render(CONFIG / "legal" / locale / f"{document}.md", get_settings())
    assert not re.search(r"\{[a-z_]+\}", text), re.findall(r"\{[a-z_]+\}", text)


def test_cards_speak_neutrally_about_other_players():
    """Issue #109: a card about players in general does not assume their gender: «a cada participante»,
    «si ya es de alguien», «el resto de la mesa», never «cada jugadora» or «si tiene dueña»."""
    wrong = re.compile(r"jugador[ae]s?\b|xogador[ae]s?\b|\bdueñ[ao]s?\b|\bdon[ao]s?\b|\bdirect[ao]\b", re.IGNORECASE)
    offenders = _offenders(wrong, (CONFIG / "cards").glob("*.yaml"))
    assert not offenders, "\n".join(offenders)
