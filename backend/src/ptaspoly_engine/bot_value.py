"""What squares are worth to a bot (#250), in cash: shared by its trades, its bids and its reserve.

- A square is worth its price (less what lifting its mortgage costs).
- Owning more of the same kind adds a bonus: a little when one street of a group is missing, a lot
  when the group is complete, some for each extra transport and for both utilities.
"""

from __future__ import annotations

from collections.abc import Collection

from .board import Board, SquareType
from .building import unmortgage_cost
from .state import GameState

RESERVE_DIVISOR = 5  # a bot keeps at least a fifth of the starting cash after buying or bidding
COMPLETE_GROUP = 1.0  # a complete group is worth its price again: rents double and it can be built on
ALMOST_GROUP = 0.2
EXTRA_TRANSIT = 0.2
BOTH_UTILITIES = 0.3
RIVAL_SHARE = 0.5  # how much of the other side's bonus a bot wants for itself


def reserve(state: GameState) -> int:
    """Cash a bot never spends on squares: enough for a few rents and taxes."""
    return state.rules.starting_cash // RESERVE_DIVISOR


def bonus(board: Board, owned: Collection[str]) -> float:
    """What a set of squares is worth together, over their prices."""
    total = 0.0
    for group in board.groups:
        streets = board.group_streets(group.id)
        have = sum(s.id in owned for s in streets)
        price = sum(s.price or 0 for s in streets)
        if streets and have == len(streets):
            total += COMPLETE_GROUP * price
        elif have and have == len(streets) - 1:
            total += ALMOST_GROUP * price
    for kind, extra in ((SquareType.TRANSIT, EXTRA_TRANSIT), (SquareType.UTILITY, BOTH_UTILITIES)):
        prices = [s.price or 0 for s in board.squares if s.type == kind and s.id in owned]
        if len(prices) > 1:
            total += extra * (len(prices) - 1) * sum(prices)
    return total


def square_value(board: Board, state: GameState, square_id: str) -> int:
    price = board.square(square_id).price or 0
    return price - unmortgage_cost(board, state, square_id) if state.properties[square_id].mortgaged else price
