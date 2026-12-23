"""Bots (#250): seats the server plays. Pure functions, like the rest of the engine.

A bot plays like «play for me» (:func:`engine.prudent_action`), the safest choice at every step,
with these differences so that it is a rival and not a wall:

- it **buys** the square it lands on when it still keeps a reserve afterwards (otherwise every
  square it declines opens an auction that makes everyone wait);
- it **pays** a debt itself when it has the cash, instead of asking the bank to sell;
- before ending its turn it **manages** what it owns, always keeping the reserve: it lifts the
  mortgages of its complete groups, builds where the rent grows most for the money, and lifts
  its other mortgages with what is left.

In a sealed auction it offers half the price of the square, or all of it when that square would
complete one of its groups, as long as it keeps the same reserve. It never mortgages on its own.
How it trades is in :mod:`ptaspoly_engine.bot_trades`.
"""

from __future__ import annotations

from .actions import Action, ActionType
from .board import Board, Square
from .building import unmortgage_cost
from .dice import Dice
from .engine import prudent_action, square_actions
from .rent import owns_full_group
from .state import GameState, Phase

RESERVE_DIVISOR = 5  # a bot keeps at least a fifth of the starting cash after buying or bidding


def reserve(state: GameState) -> int:
    """Cash a bot never spends on squares: enough for a few rents and taxes."""
    return state.rules.starting_cash // RESERVE_DIVISOR


def bot_action(board: Board, state: GameState, player_id: str, dice: Dice) -> Action | None:
    """The bot's next step in its own turn, or None when it is not its turn (or the game is over)."""
    if state.finished or state.current_player.id != player_id:
        return None
    player = state.current_player
    if state.phase == Phase.AWAITING_BUY and state.pending_buy:
        price = board.square(state.pending_buy).price or 0
        if player.cash - price >= reserve(state):
            return Action(type=ActionType.BUY, player=player_id)
    if state.phase == Phase.RAISING_FUNDS and state.debt is not None and player.cash >= state.debt.amount:
        return Action(type=ActionType.PAY_DEBT, player=player_id)
    if state.phase == Phase.MANAGE:
        return _improvement(board, state, player_id) or prudent_action(state, dice)
    return prudent_action(state, dice)


def _improvement(board: Board, state: GameState, player_id: str) -> Action | None:
    """The best use of the cash above the reserve on what the bot owns, or None to end the turn."""
    spare = state.player(player_id).cash - reserve(state)
    options = square_actions(board, state, player_id)

    def cheapest_mortgage(squares: list[Square]) -> Action | None:
        costs = [(unmortgage_cost(board, state, s.id), i, s.id) for i, s in enumerate(squares)
                 if ActionType.UNMORTGAGE in options.get(s.id, [])]
        if not costs or min(costs)[0] > spare:
            return None
        return Action(type=ActionType.UNMORTGAGE, player=player_id, square=min(costs)[2])

    owned = [s for s in board.squares if s.id in options]
    whole = [s for s in owned if s.group and owns_full_group(board, state, player_id, s.group)]
    if (lift := cheapest_mortgage(whole)) is not None:
        return lift  # nothing can be built in a group with a mortgage

    best: tuple[float, str] | None = None
    for s in whole:
        cost = board.group(s.group).build_cost
        if ActionType.BUILD not in options[s.id] or cost > spare:
            continue
        level = state.properties[s.id].level
        now = s.rents[level] * (2 if level == 0 else 1)  # a complete group already charges double
        gain = (s.rents[level + 1] - now) / cost
        if best is None or gain > best[0]:
            best = (gain, s.id)
    if best is not None:
        return Action(type=ActionType.BUILD, player=player_id, square=best[1])
    return cheapest_mortgage(owned)


def _completes_group(board: Board, state: GameState, player_id: str, square: Square) -> bool:
    if not square.group:
        return False
    return all(state.properties[s.id].owner == player_id for s in board.group_streets(square.group) if s.id != square.id)


def bot_bid(board: Board, state: GameState, player_id: str, auction_key: str) -> int | None:
    """A sealed bid for an open auction: half the square's price (all of it if it completes a group
    of the bot's), never below the minimum bid nor eating into the reserve. None means it passes."""
    auction = state.auctions.get(auction_key)
    if auction is None or state.finished:
        return None
    try:
        player = state.player(player_id)
    except KeyError:
        return None
    if player.bankrupt:
        return None
    square = board.square(auction.square)
    price, spare = square.price or 0, player.cash - reserve(state)
    amount = max(auction.min_bid, price // 2)
    if amount > spare:
        return None
    return max(amount, min(price, spare)) if _completes_group(board, state, player_id, square) else amount
