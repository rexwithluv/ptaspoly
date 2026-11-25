"""Building (casiñas / pisos universitarios) and mortgage rules."""

from __future__ import annotations

import math

from .actions import InvalidAction
from .board import Board, SquareType
from .rent import owns_full_group
from .state import HOTEL_LEVEL, GameState


def _street(board: Board, square_id: str | None):
    if square_id is None:
        raise InvalidAction("square_required")
    try:
        square = board.square(square_id)
    except KeyError:
        raise InvalidAction("unknown_square", square=square_id) from None
    return square


def _group_levels(board: Board, state: GameState, group_id: str) -> list[int]:
    return [state.properties[s.id].level for s in board.group_streets(group_id)]


def check_build(board: Board, state: GameState, player_id: str, square_id: str | None) -> int:
    """Validate a build and return its cost."""
    square = _street(board, square_id)
    if square.type != SquareType.STREET or not square.group:
        raise InvalidAction("not_buildable", square=square.id)
    prop = state.properties[square.id]
    if prop.owner != player_id:
        raise InvalidAction("not_owner", square=square.id)
    if not owns_full_group(board, state, player_id, square.group):
        raise InvalidAction("group_incomplete", square=square.id)
    if any(state.properties[s.id].mortgaged for s in board.group_streets(square.group)):
        raise InvalidAction("group_mortgaged", square=square.id)
    if prop.level >= HOTEL_LEVEL:
        raise InvalidAction("max_level", square=square.id)
    if prop.level > min(_group_levels(board, state, square.group)):
        raise InvalidAction("build_evenly", square=square.id)
    cost = board.group(square.group).build_cost
    if state.player(player_id).cash < cost:
        raise InvalidAction("insufficient_funds", amount=cost)
    if state.rules.limited_buildings:
        if prop.level == HOTEL_LEVEL - 1 and state.hotels_left < 1:
            raise InvalidAction("no_hotels_left")
        if prop.level < HOTEL_LEVEL - 1 and state.houses_left < 1:
            raise InvalidAction("no_houses_left")
    return cost


def apply_build(state: GameState, square_id: str) -> None:
    prop = state.properties[square_id]
    if prop.level == HOTEL_LEVEL - 1:
        state.hotels_left -= 1
        state.houses_left += HOTEL_LEVEL - 1
    else:
        state.houses_left -= 1
    prop.level += 1


def check_sell(board: Board, state: GameState, player_id: str, square_id: str | None) -> int:
    """Validate selling one building level and return the refund."""
    square = _street(board, square_id)
    prop = state.properties[square.id]
    if square.type != SquareType.STREET or not square.group:
        raise InvalidAction("not_buildable", square=square.id)
    if prop.owner != player_id:
        raise InvalidAction("not_owner", square=square.id)
    if prop.level == 0:
        raise InvalidAction("nothing_to_sell", square=square.id)
    if prop.level < max(_group_levels(board, state, square.group)):
        raise InvalidAction("sell_evenly", square=square.id)
    if (
        state.rules.limited_buildings
        and prop.level == HOTEL_LEVEL
        and state.houses_left < HOTEL_LEVEL - 1
    ):
        raise InvalidAction("no_houses_left")
    return board.group(square.group).build_cost // 2


def apply_sell(state: GameState, square_id: str) -> None:
    prop = state.properties[square_id]
    if prop.level == HOTEL_LEVEL:
        state.hotels_left += 1
        state.houses_left -= HOTEL_LEVEL - 1
    else:
        state.houses_left += 1
    prop.level -= 1


def check_mortgage(board: Board, state: GameState, player_id: str, square_id: str | None) -> int:
    square = _street(board, square_id)
    if not square.ownable:
        raise InvalidAction("not_ownable", square=square.id)
    prop = state.properties[square.id]
    if prop.owner != player_id:
        raise InvalidAction("not_owner", square=square.id)
    if prop.mortgaged:
        raise InvalidAction("already_mortgaged", square=square.id)
    if square.group and any(state.properties[s.id].level for s in board.group_streets(square.group)):
        raise InvalidAction("group_has_buildings", square=square.id)
    return square.mortgage_value


def unmortgage_cost(board: Board, state: GameState, square_id: str) -> int:
    mv = board.square(square_id).mortgage_value
    return mv + math.ceil(mv * state.rules.unmortgage_interest_pct / 100)


def check_unmortgage(board: Board, state: GameState, player_id: str, square_id: str | None) -> int:
    square = _street(board, square_id)
    prop = state.properties.get(square.id)
    if prop is None or prop.owner != player_id:
        raise InvalidAction("not_owner", square=square.id)
    if not prop.mortgaged:
        raise InvalidAction("not_mortgaged", square=square.id)
    cost = unmortgage_cost(board, state, square.id)
    if state.player(player_id).cash < cost:
        raise InvalidAction("insufficient_funds", amount=cost)
    return cost
