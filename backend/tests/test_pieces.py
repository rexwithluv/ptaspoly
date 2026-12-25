"""The tokens (#111): the backend accepts exactly the ones the frontend can draw, in the same order."""

import re
from pathlib import Path

from ptaspoly_api.models import PIECES
from ptaspoly_api.services.colors import MIN_DISTANCE, palette_min_distance
from ptaspoly_api.services.games import GameSettings
from ptaspoly_api.services.pieces import BOARD_PIECES

LIB = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib"
PIECE_SVELTE = LIB / "components" / "Piece.svelte"


def test_same_tokens_in_both_places():
    source = PIECE_SVELTE.read_text(encoding="utf-8")
    block = source[source.index("PIECE_GLYPHS"):source.index("export const PIECES")]
    drawn = re.findall(r"^\s{4}(\w+): \{", block, re.M)
    assert tuple(drawn) == PIECES
    assert len(PIECES) == 14 and {"queimada", "sardine", "censer", "crab"} <= set(PIECES)


def test_the_tokens_of_a_board_are_its_own_and_all_have_a_drawing():
    source = (LIB / "board-pieces.ts").read_text(encoding="utf-8")
    drawn = set(re.findall(r"^  (\w+): \[", source, re.M))
    seats = GameSettings.model_fields["max_players"].metadata
    for tokens in BOARD_PIECES.values():
        assert set(tokens) <= drawn
        assert not set(tokens) & set(PIECES)  # never offered in the profile
        assert all(len(p) <= 20 for p in tokens)  # the column's width
        assert len(tokens) >= max(getattr(m, "le", 0) for m in seats)
        assert len(set(tokens.values())) == len(tokens)
        assert palette_min_distance(tuple(tokens.values())) >= MIN_DISTANCE


def _luminance(color: str) -> float:
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_the_light_drawing_is_seen_on_every_colour():
    light = _luminance("#fffaf0") + 0.05
    for tokens in BOARD_PIECES.values():
        for piece, color in tokens.items():
            assert light / (_luminance(color) + 0.05) >= 3, piece
