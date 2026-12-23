"""How bots trade (#250): what a deal is worth to each side, what to answer and what to propose.

Pure functions, like the rest of the engine. Everything is measured in cash:

- a square is worth its price (less what lifting its mortgage costs);
- owning more of the same kind adds a bonus: a little when one street of a group is missing, a lot
  when the group is complete, some for each extra transport and for both utilities;
- a bot also minds what the deal gives the *other* side: it charges half of the bonus the other
  gains, so nobody gets the street that completes a group for its bare price.

A bot takes a deal that leaves it better off by a small margin and never pays below its reserve.
As every deal must raise the same measure, no chain of trades can milk a bot in circles.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable
from itertools import combinations

from .actions import InvalidAction, TradeOffer
from .board import Board
from .bot_value import RIVAL_SHARE, bonus, reserve, square_value
from .state import GameState
from .trades import check_trade, mortgage_interest

MARGIN = 0.05  # better off by at least this part of what it hands over
MIN_MARGIN = 10
ROUND_TO = 10  # the sums a bot asks for or offers
MAX_CANDIDATES = 8  # squares it considers giving, in ones and in pairs


def _interest(board: Board, state: GameState, squares: Iterable[str]) -> int:
    if not state.rules.mortgaged_transfer_interest:
        return 0
    return sum(mortgage_interest(board, state, s) for s in squares if state.properties[s].mortgaged)


def trade_gain(board: Board, state: GameState, offer: TradeOffer, player_id: str) -> float:
    """What the deal adds to one side, in cash, less its share of what it adds to the other.

    It does not check that the deal is valid (:func:`bot_accepts` does)."""
    fee_from, fee_to = _interest(board, state, offer.receive_squares), _interest(board, state, offer.give_squares)
    give, receive, cash = offer.give_squares, offer.receive_squares, offer.receive_cash - offer.give_cash
    cards, fee, other = offer.receive_jail_cards - offer.give_jail_cards, fee_from, offer.to_player
    if player_id == offer.to_player:
        give, receive, cash, cards, fee, other = receive, give, -cash, -cards, fee_to, offer.from_player
    mine, theirs = set(state.owned_by(player_id)), set(state.owned_by(other))
    gained = bonus(board, mine - set(give) | set(receive)) - bonus(board, mine)
    rival = bonus(board, theirs - set(receive) | set(give)) - bonus(board, theirs)
    squares = sum(square_value(board, state, s) for s in receive) - sum(square_value(board, state, s) for s in give)
    return squares + gained + cash + cards * state.rules.jail_fine - fee - RIVAL_SHARE * max(0.0, rival)


def _margin(board: Board, state: GameState, squares: Iterable[str]) -> float:
    return max(MIN_MARGIN, MARGIN * sum(board.square(s).price or 0 for s in squares))


def _spends(offer: TradeOffer, player_id: str, fees: tuple[int, int]) -> int:
    paid = offer.give_cash - offer.receive_cash
    return paid + fees[0] if player_id == offer.from_player else fees[1] - paid


def bot_accepts(board: Board, state: GameState, offer: TradeOffer, player_id: str) -> bool:
    """Whether a bot wants this deal, on either side of it. False too when it is not valid."""
    try:
        fees = check_trade(board, state, offer)
    except InvalidAction:
        return False
    spends = _spends(offer, player_id, fees)
    if spends > 0 and state.player(player_id).cash - spends < reserve(state):
        return False
    gives = offer.give_squares if player_id == offer.from_player else offer.receive_squares
    return trade_gain(board, state, offer, player_id) >= _margin(board, state, gives)


def _with_cash(offer: TradeOffer, cash: int) -> TradeOffer:
    """The same squares and cards, with ``cash`` from the one who offers (negative: to them)."""
    return offer.model_copy(update={"give_cash": max(0, cash), "receive_cash": max(0, -cash)})


def bot_counter(board: Board, state: GameState, offer: TradeOffer) -> TradeOffer | None:
    """The bot's answer to a deal it does not want: the same one with the cash it would take.

    None when no sum the other side has makes it worth it."""
    bot = offer.to_player
    mirror = TradeOffer(
        from_player=bot, to_player=offer.from_player,
        give_squares=offer.receive_squares, give_jail_cards=offer.receive_jail_cards,
        give_cash=offer.receive_cash,
        receive_squares=offer.give_squares, receive_jail_cards=offer.give_jail_cards,
        receive_cash=offer.give_cash,
    )
    if not (mirror.give_squares or mirror.give_jail_cards):
        return None  # it was only asked for money: nothing to put a price on
    lacks = _margin(board, state, mirror.give_squares) - trade_gain(board, state, mirror, bot)
    cash = mirror.give_cash - mirror.receive_cash - math.ceil(max(0.0, lacks) / ROUND_TO) * ROUND_TO
    counter = _with_cash(mirror, cash)
    return counter if counter != mirror and bot_accepts(board, state, counter, bot) else None


def _priced(board: Board, state: GameState, offer: TradeOffer) -> TradeOffer | None:
    """The deal with cash that suits both sides, or None. No cash when the plain swap is fine."""
    me, other = offer.from_player, offer.to_player
    least = _margin(board, state, offer.receive_squares) - trade_gain(board, state, offer, other)
    most = trade_gain(board, state, offer, me) - _margin(board, state, offer.give_squares)
    low, high = math.ceil(least / ROUND_TO) * ROUND_TO, math.floor(most / ROUND_TO) * ROUND_TO
    if low > high:
        return None
    priced = _with_cash(offer, min(max(0, low), high))
    # the other side is measured as a bot would, its reserve included: a fair offer, also to a person
    return priced if all(bot_accepts(board, state, priced, p) for p in (me, other)) else None


def _balanced(board: Board, state: GameState, offer: TradeOffer, keep: int) -> tuple[float, TradeOffer] | None:
    """The deal with the cash that leaves both sides equally better off, and by how much; or None.

    The other side is measured as a bot would be; the one who offers ends with at least ``keep``."""
    me, other = offer.from_player, offer.to_player
    mine, theirs = trade_gain(board, state, offer, me), trade_gain(board, state, offer, other)
    low = math.ceil((_margin(board, state, offer.receive_squares) - theirs) / ROUND_TO) * ROUND_TO
    room = state.player(me).cash - _interest(board, state, offer.receive_squares) - keep
    high = math.floor(min(mine - _margin(board, state, offer.give_squares), room) / ROUND_TO) * ROUND_TO
    if low > high:
        return None
    even = round((mine - theirs) / 2 / ROUND_TO) * ROUND_TO
    deal = _with_cash(offer, min(max(even, low), high))
    if not bot_accepts(board, state, deal, other):
        return None
    return min(trade_gain(board, state, deal, p) for p in (me, other)), deal


def suggest_trade(board: Board, state: GameState, player_id: str, square_id: str) -> TradeOffer | None:
    """A fair deal for a person who wants someone else's square: cash, or up to two loose squares and
    cash, so that both sides come out equally better off. None when nothing suits both.

    It would rather leave them the reserve a bot keeps; if no deal does, it may use all their cash.
    Everything it looks at (who owns what, and the cash) is in sight of the whole table."""
    owner = state.properties[square_id].owner if square_id in state.properties else None
    if state.finished or owner in (None, player_id):
        return None
    group = board.square(square_id).group
    mine = set(state.owned_by(player_id))
    built = {s.group for s in board.squares if s.group and state.properties[s.id].level}
    whole = {g.id for g in board.groups if mine.issuperset(s.id for s in board.group_streets(g.id))}
    loose = [s for s in board.squares if s.id in mine and (s.group is None or s.group not in {group, *built, *whole})]
    theirs = set(state.owned_by(owner)) - {square_id}
    loose.sort(key=lambda s: bonus(board, theirs) - bonus(board, theirs | {s.id}))
    spare = [s.id for s in loose[:MAX_CANDIDATES]]
    for keep in (reserve(state), 0):
        best: tuple[float, TradeOffer] | None = None
        for give in ((), *combinations(spare, 1), *combinations(spare, 2)):
            found = _balanced(board, state, TradeOffer(from_player=player_id, to_player=owner, give_squares=list(give),
                                                       receive_squares=[square_id]), keep)
            if found and (best is None or found[0] > best[0]):
                best = found
        if best:
            return best[1]
    return None


def bot_proposal(
    board: Board, state: GameState, player_id: str, partners: Collection[str],
    asked: Collection[tuple[str, frozenset[str]]] = (),
) -> TradeOffer | None:
    """The best deal a bot can propose to one of ``partners`` to complete one of its groups.

    ``asked`` holds what not to insist on: (player, squares wanted from them).
    """
    if state.finished or state.player(player_id).bankrupt:
        return None
    mine = set(state.owned_by(player_id))
    built = {s.group for s in board.squares if s.group and state.properties[s.id].level}
    whole = {g.id for g in board.groups if mine.issuperset(s.id for s in board.group_streets(g.id))}
    best: tuple[float, TradeOffer] | None = None
    for group in (g.id for g in board.groups):
        streets = [s.id for s in board.group_streets(group)]
        missing = [s for s in streets if s not in mine]
        if group in built or not missing or len(missing) == len(streets):
            continue
        owners = {state.properties[s].owner for s in missing}
        other = owners.pop()
        if owners or other is None or other not in partners or state.player(other).bankrupt:
            continue
        if (other, frozenset(missing)) in asked:
            continue
        theirs = set(state.owned_by(other)) - set(missing)
        loose = [s for s in board.squares if s.id in mine and s.group != group and s.group not in built | whole]
        # first what is worth more to them than its price
        loose.sort(key=lambda s: bonus(board, theirs) - bonus(board, theirs | {s.id}))
        spare = [s.id for s in loose[:MAX_CANDIDATES]]
        for give in ((), *combinations(spare, 1), *combinations(spare, 2)):
            deal = _priced(board, state, TradeOffer(from_player=player_id, to_player=other,
                                                    give_squares=list(give), receive_squares=missing))
            if deal is None:
                continue
            gain = trade_gain(board, state, deal, player_id)
            if best is None or gain > best[0]:
                best = (gain, deal)
    return best[1] if best else None
