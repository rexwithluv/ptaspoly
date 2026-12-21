"""The tokens (#111): the backend accepts exactly the ones the frontend can draw, in the same order."""

import re
from pathlib import Path

from ptaspoly_api.models import PIECES

PIECE_SVELTE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "components" / "Piece.svelte"


def test_same_tokens_in_both_places():
    source = PIECE_SVELTE.read_text(encoding="utf-8")
    block = source[source.index("PIECE_GLYPHS"):source.index("export const PIECES")]
    drawn = re.findall(r"^\s{4}(\w+): \{", block, re.M)
    assert tuple(drawn) == PIECES
    assert len(PIECES) == 14 and {"queimada", "sardine", "censer", "crab"} <= set(PIECES)
