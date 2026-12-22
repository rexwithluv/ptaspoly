"""Validation of trades between players (phase 2). Pure functions, no side effects."""

from __future__ import annotations

import math

from .actions import InvalidAction, TradeOffer
from .board import Board
from .state import GameState, PlayerState


def mortgage_interest(board: Board, state: GameState, square_id: str) -> int:
    """Interest due when a mortgaged property changes hands (classic rule: 10 % of the mortgage)."""
    mv = board.square(square_id).mortgage_value
    return math.ceil(mv * state.rules.unmortgage_interest_pct / 100)


def _party(state: GameState, player_id: str) -> PlayerState:
    try:
        player = state.player(player_id)
    except KeyError:
        raise InvalidAction("not_in_game") from None
    if player.bankrupt:
        raise InvalidAction("player_out", player=player_id)
    if state.debt is not None and state.current_player.id == player_id:
        raise InvalidAction("player_in_debt", player=player_id)
    return player


def _check_square(board: Board, state: GameState, square_id: str, owner: str) -> None:
    try:
        square = board.square(square_id)
    except KeyError:
        raise InvalidAction("unknown_square", square=square_id) from None
    if not square.ownable:
        raise InvalidAction("not_ownable", square=square_id)
    if state.properties[square_id].owner != owner:
        raise InvalidAction("trade_not_owner", square=square_id)
    if square.group and any(state.properties[s.id].level for s in board.group_streets(square.group)):
        raise InvalidAction("group_has_buildings", square=square_id)


def check_trade(board: Board, state: GameState, offer: TradeOffer) -> tuple[int, int]:
    """Validate a trade. Returns the mortgage interest each side would pay (from, to)."""
    if offer.from_player == offer.to_player:
        raise InvalidAction("trade_same_player")
    a = _party(state, offer.from_player)
    b = _party(state, offer.to_player)
    give, receive = offer.give_squares, offer.receive_squares
    if len(set(give)) != len(give) or len(set(receive)) != len(receive) or set(give) & set(receive):
        raise InvalidAction("trade_invalid")
    if not (give or receive or offer.give_cash or offer.receive_cash or offer.give_jail_cards
            or offer.receive_jail_cards):
        raise InvalidAction("trade_empty")
    for sid in give:
        _check_square(board, state, sid, a.id)
    for sid in receive:
        _check_square(board, state, sid, b.id)
    if a.cash < offer.give_cash:
        raise InvalidAction("trade_insufficient_funds", player=a.id)
    if b.cash < offer.receive_cash:
        raise InvalidAction("trade_insufficient_funds", player=b.id)
    if len(a.jail_cards) < offer.give_jail_cards or len(b.jail_cards) < offer.receive_jail_cards:
        raise InvalidAction("trade_no_jail_card")
    if state.rules.two_sided_trades and not (
        (give or offer.give_cash or offer.give_jail_cards) and (receive or offer.receive_cash or offer.receive_jail_cards)
    ):
        raise InvalidAction("trade_one_sided")
    fee_a = fee_b = 0
    if state.rules.mortgaged_transfer_interest:
        fee_a = sum(mortgage_interest(board, state, s) for s in receive if state.properties[s].mortgaged)
        fee_b = sum(mortgage_interest(board, state, s) for s in give if state.properties[s].mortgaged)
        if a.cash - offer.give_cash + offer.receive_cash < fee_a:
            raise InvalidAction("trade_cannot_pay_interest", player=a.id)
        if b.cash - offer.receive_cash + offer.give_cash < fee_b:
            raise InvalidAction("trade_cannot_pay_interest", player=b.id)
    return fee_a, fee_b
