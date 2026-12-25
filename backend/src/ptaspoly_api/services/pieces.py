"""The tokens of each board. Most boards use the ones everyone picks in their profile (``PIECES``) with
each person's colour. A board listed here has its own instead: only there, one per person and each with
its colour, so the profile's token and colour are never touched. Drawings: ``frontend/src/lib/board-pieces.ts``."""

from __future__ import annotations

import secrets

from ..models import PIECES, Game

# board id -> token -> its colour. Every pair of colours stands apart, also for colour-blind players
# (services.colors), and the light drawing reaches 3:1 on each one (tests/test_pieces.py)
BOARD_PIECES: dict[str, dict[str, str]] = {
    "boyberry": {
        "berry": "#770439", "fan": "#267d68", "mirrorball": "#7591ab", "cocktail": "#849800", "mask": "#1b150c",
        "lips": "#e9096b", "padlock": "#37337c", "aubergine": "#7e3dbc", "peach": "#db7350", "splash": "#3397d7",
        "heel": "#ba0c11",
    },
}


def pieces_of(board_id: str) -> tuple[str, ...]:
    return tuple(BOARD_PIECES.get(board_id, PIECES))


def fixed_color(board_id: str, piece: str) -> str | None:
    """The colour that comes with the token on a board with tokens of its own; None elsewhere."""
    return BOARD_PIECES.get(board_id, {}).get(piece)


def is_free(game: Game, piece: str) -> bool:
    return piece in pieces_of(game.board_id) and piece not in {p.piece for p in game.participants}


def seat_piece(game: Game, *wanted: str | None) -> str | None:
    """The token of someone who sits down: the first one wanted that this board has and nobody holds,
    else a free one (any of them on a board with its own, where nobody has a usual one)."""
    for piece in wanted:
        if piece and is_free(game, piece):
            return piece
    free = [p for p in pieces_of(game.board_id) if is_free(game, p)]
    if not free:  # pragma: no cover - more tokens than seats
        return None
    return secrets.choice(free) if game.board_id in BOARD_PIECES else free[0]
