"""Casiña rules engine: pure Python, no web or database dependencies."""

from .actions import SYSTEM_PLAYER, Action, ActionType, Bid, Event, InvalidAction, TradeOffer
from .board import Board, SquareType
from .config_loader import list_boards, load_board
from .dice import Dice, FixedDice, SecureDice, SeededDice
from .engine import ActionResult, allowed_actions, apply_action, max_raisable, new_game, square_actions
from .rent import compute_rent, net_worth
from .state import GameState, Phase, Rules
from .trades import check_trade, mortgage_interest

__all__ = [
    "Action",
    "ActionResult",
    "ActionType",
    "Bid",
    "Board",
    "Dice",
    "Event",
    "FixedDice",
    "GameState",
    "InvalidAction",
    "Phase",
    "Rules",
    "SYSTEM_PLAYER",
    "SecureDice",
    "SeededDice",
    "SquareType",
    "TradeOffer",
    "allowed_actions",
    "apply_action",
    "check_trade",
    "compute_rent",
    "list_boards",
    "load_board",
    "max_raisable",
    "mortgage_interest",
    "net_worth",
    "new_game",
    "square_actions",
]
