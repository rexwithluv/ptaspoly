"""Load board templates and card decks from YAML files.

Layout of the configuration directory::

    config/
      boards/<board_id>.yaml   # squares, groups, prices, rents
      cards/<file>.yaml        # decks referenced by boards
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .board import Board, Deck


def _read_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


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
