"""Rent and net-worth calculations."""

from __future__ import annotations

from .board import Board, Square, SquareType
from .state import GameState


def owns_full_group(board: Board, state: GameState, player_id: str, group_id: str) -> bool:
    return all(state.properties[s.id].owner == player_id for s in board.group_streets(group_id))


def count_owned_of_type(board: Board, state: GameState, player_id: str, square_type: SquareType) -> int:
    return sum(
        1 for s in board.squares if s.type == square_type and state.properties[s.id].owner == player_id
    )


def compute_rent(
    board: Board,
    state: GameState,
    square: Square,
    dice_total: int,
    rent_multiplier: int = 1,
    dice_multiplier: int | None = None,
) -> int:
    prop = state.properties[square.id]
    owner = prop.owner
    if owner is None or prop.mortgaged:
        return 0
    if square.type == SquareType.STREET:
        assert square.rents and square.group
        if prop.level > 0:
            return square.rents[prop.level]
        base = square.rents[0]
        return base * 2 if owns_full_group(board, state, owner, square.group) else base
    if square.type == SquareType.TRANSIT:
        assert square.rents
        n = count_owned_of_type(board, state, owner, SquareType.TRANSIT)
        return square.rents[min(n, len(square.rents)) - 1] * rent_multiplier
    if square.type == SquareType.UTILITY:
        assert square.multipliers
        n = count_owned_of_type(board, state, owner, SquareType.UTILITY)
        mult = dice_multiplier or square.multipliers[min(n, len(square.multipliers)) - 1]
        return dice_total * mult
    return 0


def net_worth(board: Board, state: GameState, player_id: str) -> int:
    player = state.player(player_id)
    total = player.cash
    for sid in state.owned_by(player_id):
        sq = board.square(sid)
        prop = state.properties[sid]
        total += sq.mortgage_value if prop.mortgaged else (sq.price or 0)
        if prop.level and sq.group:
            total += prop.level * board.group(sq.group).build_cost
    return total
