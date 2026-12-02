from pathlib import Path

import pytest

from ptaspoly_engine import FixedDice, Rules, load_board, new_game

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


@pytest.fixture(scope="session")
def board():
    return load_board(CONFIG_DIR, "default")


@pytest.fixture
def game(board):
    """A 3-player game with fixed seat order a, b, c and a programmable dice."""

    def _make(rules: Rules | None = None, rolls=()):
        dice = FixedDice(rolls)
        result = new_game(board, ["a", "b", "c"], rules or Rules(), dice)
        return result.state, dice

    return _make
