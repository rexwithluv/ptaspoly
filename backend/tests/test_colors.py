"""Player colours stay apart for every kind of colour vision (issue #75)."""

import re
from pathlib import Path

from ptaspoly_api.services.colors import (
    MIN_DISTANCE,
    PLAYER_PALETTE,
    distance,
    palette_min_distance,
    pick_distinct,
)

ROOT = Path(__file__).resolve().parents[2]


def test_palette_is_distinguishable_with_any_colour_vision():
    assert len(PLAYER_PALETTE) >= 8
    assert palette_min_distance(PLAYER_PALETTE) >= MIN_DISTANCE


def test_simulation_catches_classic_confusions():
    # red and green look alike with deuteranopia although far apart for normal vision
    assert distance("#b13027", "#366c29") < 20
    assert distance("#ffffff", "#000000") > 90
    assert distance("#0072b2", "#0072b2") == 0


def test_pick_distinct_avoids_taken_colours():
    assert pick_distinct([]) == PLAYER_PALETTE[0]
    assert pick_distinct([PLAYER_PALETTE[0]]) == PLAYER_PALETTE[1]
    # a near-copy of the first palette colour counts as taking it
    assert pick_distinct(["#0570b0"]) == PLAYER_PALETTE[1]


def test_frontend_offers_the_same_palette():
    ts = (ROOT / "frontend/src/lib/colors.ts").read_text()
    palette = ts[ts.index("export const PLAYER_PALETTE"):ts.index("] as const", ts.index("export const PLAYER_PALETTE"))]
    assert tuple(re.findall(r"'(#[0-9a-f]{6})'", palette)) == PLAYER_PALETTE
    # the picker shows the same colours, in another order (PALETTE_SHOWN)
    shown = ts[ts.index("export const PALETTE_SHOWN"):]
    assert sorted(re.findall(r"'(#[0-9a-f]{6})'", shown)) == sorted(PLAYER_PALETTE)
