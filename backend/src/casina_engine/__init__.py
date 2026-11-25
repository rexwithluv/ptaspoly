"""Casiña rules engine: pure Python, no web or database dependencies."""

from .actions import Action, ActionType, Event, InvalidAction
from .board import Board, SquareType
from .config_loader import list_boards, load_board
from .dice import Dice, FixedDice, SecureDice, SeededDice
from .engine import ActionResult, allowed_actions, apply_action, new_game
from .rent import compute_rent, net_worth
from .state import GameState, Phase, Rules

__all__ = [
    "Action",
    "ActionResult",
    "ActionType",
    "Board",
    "Dice",
    "Event",
    "FixedDice",
    "GameState",
    "InvalidAction",
    "Phase",
    "Rules",
    "SecureDice",
    "SeededDice",
    "SquareType",
    "allowed_actions",
    "apply_action",
    "compute_rent",
    "list_boards",
    "load_board",
    "net_worth",
    "new_game",
]
