"""Who a game is for (#23): everyone, a little spicy, or adults only.

It comes from the board (config/boards/*.yaml), the jail chosen (config/jails.yaml) and the
streetlights. Worked out with today's boards, never saved: games created before this have it too.
The same sum is in frontend/src/lib/tone.ts, for the game that is being created.
"""

from __future__ import annotations

from functools import lru_cache

from ptaspoly_engine import list_boards, list_jails, load_board

from ..models import Game
from ..settings import get_settings


@lru_cache(maxsize=32)
def _board_tones(board_id: str) -> tuple[str | None, dict[str, str | None]]:
    """The tone of a board and of each jail it can have; nothing for a retired board."""
    config = get_settings().config_dir
    if board_id not in list_boards(config):
        return None, {}
    return load_board(config, board_id).tone, {k: j.tone for k, j in list_jails(config, board_id).items()}


def tone_of(board_id: str, jail: str | None = None, streetlights: bool = False) -> str | None:
    board, jails = _board_tones(board_id)
    if board is None or board == "adult":
        return board
    if streetlights:
        return "spicy"
    return jails.get(jail) or board if jail else board


def game_tone(game: Game) -> str | None:
    settings = game.settings or {}
    return tone_of(game.board_id, settings.get("jail"), bool((settings.get("rules") or {}).get("streetlights")))


def adult_boards() -> list[str]:
    return [b for b in list_boards(get_settings().config_dir) if _board_tones(b)[0] == "adult"]
