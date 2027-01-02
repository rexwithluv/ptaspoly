"""Load board templates and card decks from YAML files.

Layout of the configuration directory::

    config/
      boards/<board_id>.yaml   # squares, groups, prices, rents
      cards/<file>.yaml        # decks referenced by boards
      jails.yaml               # other jails to choose from (#294)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .board import Board, Deck, Jail

# the same safe reader, written in C when it is there: about eight times faster
_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _read_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_Loader)  # noqa: S506 (a safe loader)


def load_board(config_dir: Path | str, board_id: str) -> Board:
    config_dir = Path(config_dir)
    if "/" in board_id or "\\" in board_id or board_id.startswith("."):
        raise ValueError("invalid board id")
    raw = _read_yaml(config_dir / "boards" / f"{board_id}.yaml")
    decks: dict[str, Any] = {}
    for deck_id, ref in (raw.pop("decks", None) or {}).items():
        deck_raw = _read_yaml(config_dir / "cards" / ref) if isinstance(ref, str) else ref
        deck_raw.setdefault("id", deck_id)
        decks[deck_id] = Deck.model_validate(deck_raw)
    raw["decks"] = decks
    board = Board.model_validate(raw)
    if board.id != board_id:
        raise ValueError(f"board file {board_id}.yaml declares id {board.id!r}")
    return board


def list_boards(config_dir: Path | str) -> list[str]:
    return sorted(p.stem for p in (Path(config_dir) / "boards").glob("*.yaml"))


def list_jails(config_dir: Path | str, board_id: str) -> dict[str, Jail]:
    """The jails a game on this board can choose from, besides the board's own. Some boards keep theirs."""
    path = Path(config_dir) / "jails.yaml"
    raw = _read_yaml(path) if path.is_file() else {}
    if board_id in raw.get("fixed", []):
        return {}
    return {jail_id: Jail.model_validate(j) for jail_id, j in raw.get("jails", {}).items()}


def starting_board(config_dir: Path | str, board_id: str) -> Board:
    """The board as «Nueva partida» offers it, with its starting jail: to show it before playing. Its tone
    is the one it has with that jail."""
    board = load_board(config_dir, board_id)
    if board.starts.jail is None:
        return board
    jail = list_jails(config_dir, board_id)[board.starts.jail]
    return with_jail(board, board.starts.jail, jail).model_copy(update={"tone": jail.tone or board.tone})


def with_jail(board: Board, jail_id: str, jail: Jail) -> Board:
    """A copy of the board with that jail: its two corners and the cards that send you there or get you out."""
    squares = [
        s.model_copy(update=dict(getattr(jail, s.type))) if s.type in ("jail", "go_to_jail") else s
        for s in board.squares
    ]
    decks = {
        deck_id: deck.model_copy(update={"cards": [
            c.model_copy(update={"text": getattr(jail.cards[deck_id], c.effect.type), "alt": None})
            if c.effect.type in ("go_to_jail", "get_out_card") else c
            for c in deck.cards
        ]})
        for deck_id, deck in board.decks.items()
    }
    return board.model_copy(update={"jail": jail_id, "squares": squares, "decks": decks})
