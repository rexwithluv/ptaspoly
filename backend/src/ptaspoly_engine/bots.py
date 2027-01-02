"""Bots (#250): seats the server plays. Pure functions, like the rest of the engine.

A bot plays like «play for me» (:func:`engine.prudent_action`), the safest choice at every step,
with these differences so that it is a rival and not a wall:

- it **buys** the square it lands on when it still keeps a reserve afterwards (otherwise every
  square it declines opens an auction that makes everyone wait), and mortgages loose squares to
  afford the street that completes a group;
- it **leaves Cruising** with its card or paying while there is plenty to buy;
- about to go bankrupt, it **prays** if the game has «Perdón divino» (nobody has to wait for it);
- it **pays** a debt itself when it has the cash, instead of asking the bank to sell;
- before ending its turn it **manages** what it owns, always keeping the reserve: it lifts the
  mortgages of its complete groups, builds where the rent grows most for the money, and lifts
  its other mortgages with what is left.

What it bids in a sealed auction depends on what the square is worth to it (``bot_value``) and on chance.
How it trades is in :mod:`ptaspoly_engine.bot_trades`.
"""

from __future__ import annotations

from .actions import Action, ActionType
from .board import Board, Square
from .bot_value import RIVAL_SHARE, bonus, reserve
from .building import unmortgage_cost
from .dice import Dice
from .engine import IDOLS, prudent_action, square_actions
from .rent import owns_full_group
from .state import GameState, Phase

# what part of what a square is worth to it a bot bids: drawn each time, so that nobody can count on it.
# The winner pays its own bid: in simulated games, bidding from 50 to 90 % won fewer games, not more
BID_PERCENT = ("40", "45", "50", "55", "60", "65")
OPEN_BOARD = 4  # it pays to leave Cruising while at least one square in this many has no owner
CONFESSION = ("good", "good", "bad")  # a bot tells the truth, and it is no saint


def bot_action(board: Board, state: GameState, player_id: str, dice: Dice) -> Action | None:
    """The bot's next step in its own turn, or None when it is not its turn (or the game is over)."""
    if state.finished or state.current_player.id != player_id:
        return None
    player = state.current_player
    if state.phase == Phase.AWAITING_BUY and state.pending_buy:
        square = board.square(state.pending_buy)
        lacks = (square.price or 0) + reserve(state) - player.cash
        if lacks <= 0:
            return Action(type=ActionType.BUY, player=player_id)
        if _completes_group(board, state, player_id, square) and (raised := _raise(board, state, player_id, lacks)):
            return raised
    if state.phase == Phase.IN_JAIL and _wants_out(board, state):
        if player.jail_cards:
            return Action(type=ActionType.USE_JAIL_CARD, player=player_id)
        if player.cash - state.rules.jail_fine >= reserve(state):
            return Action(type=ActionType.PAY_JAIL_FINE, player=player_id)
    if state.phase == Phase.PRAYER and state.prayer is not None:
        answers = [dice.shuffle(list(CONFESSION))[0] for _ in state.prayer.questions]
        idols = IDOLS.get(board.voice)
        idol = dice.shuffle(list(idols))[0] if idols else None
        return Action(type=ActionType.PRAY, player=player_id, answers=answers, idol=idol)
    if state.phase == Phase.RAISING_FUNDS and state.debt is not None and player.cash >= state.debt.amount:
        return Action(type=ActionType.PAY_DEBT, player=player_id)
    if state.phase == Phase.MANAGE:
        return _improvement(board, state, player_id) or prudent_action(state, dice)
    return prudent_action(state, dice)


def _wants_out(board: Board, state: GameState) -> bool:
    """While there is plenty to buy, a turn in Cruising is a turn lost; later it is the safest place."""
    owners = [p.owner for p in state.properties.values()]
    return owners.count(None) * OPEN_BOARD >= len(owners)


def _raise(board: Board, state: GameState, player_id: str, amount: int) -> Action | None:
    """Mortgage a square outside its complete groups to reach ``amount``, or None if all of them would not do."""
    options = square_actions(board, state, player_id)
    values = sorted(
        (s.mortgage_value, s.id) for s in board.squares
        if ActionType.MORTGAGE in options.get(s.id, [])
        and not (s.group and owns_full_group(board, state, player_id, s.group))
        and s.group != board.square(state.pending_buy or s.id).group
    )
    if sum(v for v, _ in values) < amount:
        return None
    enough = [x for x in values if x[0] >= amount]  # the smallest one that does it alone, or the largest and go on
    return Action(type=ActionType.MORTGAGE, player=player_id, square=(enough[0] if enough else values[-1])[1])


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


def bot_bid(board: Board, state: GameState, player_id: str, auction_key: str, dice: Dice) -> int | None:
    """A sealed bid for an open auction, or None to pass.

    It starts from what the square is worth to the bot: its price, what it adds to what it owns and
    part of what it would add to whoever wants it most. It bids a part of that drawn at random,
    never below the minimum bid nor eating into the reserve."""
    auction = state.auctions.get(auction_key)
    if auction is None or state.finished:
        return None
    try:
        player = state.player(player_id)
    except KeyError:
        return None
    if player.bankrupt:
        return None

    def adds(who: str) -> float:
        owned = set(state.owned_by(who))
        return bonus(board, owned | {auction.square}) - bonus(board, owned)

    rival = max((adds(p.id) for p in state.players if p.id != player_id and not p.bankrupt), default=0.0)
    worth = (board.square(auction.square).price or 0) + adds(player_id) + RIVAL_SHARE * rival
    amount = max(auction.min_bid, int(worth * int(dice.shuffle(list(BID_PERCENT))[0]) / 100))
    spare = player.cash - reserve(state)
    return min(amount, spare) if spare >= auction.min_bid else None
