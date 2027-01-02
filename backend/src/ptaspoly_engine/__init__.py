"""Casiña rules engine: pure Python, no web or database dependencies."""

from .actions import SYSTEM_PLAYER, Action, ActionType, Bid, Event, InvalidAction, TradeOffer
from .board import Board, SquareType
from .bot_trades import bot_accepts, bot_counter, bot_proposal, suggest_trade
from .bots import bot_action, bot_bid
from .config_loader import list_boards, list_jails, load_board, starting_board, with_jail
from .dice import Dice, FixedDice, SecureDice, SeededDice
from .engine import (
    ActionResult,
    allowed_actions,
    apply_action,
    group_builds,
    max_raisable,
    new_game,
    prudent_action,
    square_actions,
)
from .invariants import check_invariants
from .rent import compute_rent, net_worth
from .state import RULES_VERSION, GameState, Phase, Rules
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
    "RULES_VERSION",
    "SYSTEM_PLAYER",
    "SecureDice",
    "SeededDice",
    "SquareType",
    "TradeOffer",
    "allowed_actions",
    "apply_action",
    "bot_accepts",
    "bot_action",
    "bot_bid",
    "bot_counter",
    "bot_proposal",
    "check_invariants",
    "check_trade",
    "compute_rent",
    "group_builds",
    "list_boards",
    "list_jails",
    "load_board",
    "starting_board",
    "with_jail",
    "max_raisable",
    "mortgage_interest",
    "net_worth",
    "new_game",
    "prudent_action",
    "square_actions",
    "suggest_trade",
]
