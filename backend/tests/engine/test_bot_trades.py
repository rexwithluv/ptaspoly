"""How bots trade (#250): what they accept, what they ask for and what they propose."""

import pytest

from ptaspoly_engine import (
    ActionType,
    Rules,
    TradeOffer,
    apply_action,
    bot_accepts,
    bot_counter,
    bot_proposal,
    check_trade,
    suggest_trade,
)
from ptaspoly_engine.actions import Action
from ptaspoly_engine.bot_trades import trade_gain
from ptaspoly_engine.bots import reserve
from ptaspoly_engine.rent import owns_full_group


def _streets(board, n):
    return [s.id for s in board.group_streets(board.groups[n].id)]


def _price(board, *squares):
    return sum(board.square(s).price for s in squares)


@pytest.fixture
def table(game, board):
    """Players a and b with the squares given to each."""
    def build(a=(), b=(), rules=None):
        state, dice = game(rules=rules)
        for owner, squares in (("a", a), ("b", b)):
            for s in squares:
                state.properties[s].owner = owner
        return state, dice
    return build


def _offer(**kw):
    return TradeOffer(from_player="a", to_player="b", **kw)


def test_accepts_only_what_leaves_it_better_off(table, board):
    street = _streets(board, 2)[0]
    state, _ = table(b=[street])
    price = _price(board, street)
    assert not bot_accepts(board, state, _offer(give_cash=price, receive_squares=[street]), "b")
    assert bot_accepts(board, state, _offer(give_cash=price + 30, receive_squares=[street]), "b")
    assert not bot_accepts(board, state, _offer(give_cash=50, receive_cash=50), "b")
    assert not bot_accepts(board, state, _offer(give_cash=10_000, receive_squares=[street]), "b")  # a does not have it


def test_charges_more_for_the_street_that_completes_a_group(table, board):
    *most, last = _streets(board, 2)
    state, _ = table(a=most, b=[last])
    fair = _offer(give_cash=_price(board, last) + 30, receive_squares=[last])
    assert not bot_accepts(board, state, fair, "b")
    counter = bot_counter(board, state, fair)
    assert counter.from_player == "b" and counter.give_squares == [last]
    assert counter.receive_cash > 1.5 * _price(board, last)
    assert bot_accepts(board, state, counter, "b")
    check_trade(board, state, counter)
    # and nothing to ask for when a cannot pay it
    state.player("a").cash = 100
    assert bot_counter(board, state, _offer(give_cash=10, receive_squares=[last])) is None


def test_never_pays_below_its_reserve(table, board):
    street = _streets(board, 2)[0]
    state, _ = table(a=[street])
    offer = _offer(give_squares=[street], receive_cash=100)
    state.player("b").cash = reserve(state) + 100
    assert bot_accepts(board, state, offer, "b")
    state.player("b").cash -= 1
    assert not bot_accepts(board, state, offer, "b")


def test_a_mortgaged_square_is_worth_less(table, board):
    street = _streets(board, 2)[0]
    state, _ = table(a=[street])
    offer = _offer(give_squares=[street], receive_cash=_price(board, street) - 30)
    assert bot_accepts(board, state, offer, "b")
    state.properties[street].mortgaged = True
    assert not bot_accepts(board, state, offer, "b")


def test_no_counter_when_it_is_only_asked_for_money(table, board):
    street = _streets(board, 2)[0]
    state, _ = table(a=[street])
    assert bot_counter(board, state, _offer(give_squares=[street], receive_cash=1000)) is None


def test_swaps_to_complete_a_group_until_nothing_is_left_to_gain(table, board):
    x, y = _streets(board, 2), _streets(board, 3)
    state, dice = table(a=[*x[:-1], y[-1]], b=[*y[:-1], x[-1]])
    deals = 0
    while (deal := bot_proposal(board, state, "a", {"b"})) is not None:
        assert bot_accepts(board, state, deal, "a") and bot_accepts(board, state, deal, "b")
        state = apply_action(board, state, Action(type=ActionType.EXECUTE_TRADE, player="b", trade=deal), dice).state
        wanted = board.square(deal.receive_squares[0]).group
        assert owns_full_group(board, state, "a", wanted)
        deals += 1
    assert 1 <= deals <= 3


def test_buys_the_street_it_lacks_also_when_gifts_are_forbidden(table, board):
    *most, last = _streets(board, 2)
    state, _ = table(a=most, b=[last], rules=Rules(two_sided_trades=True))
    deal = bot_proposal(board, state, "a", {"b"})
    assert deal.receive_squares == [last] and deal.give_cash > _price(board, last)
    assert trade_gain(board, state, deal, "a") > 0


def test_nothing_to_propose(table, board):
    *most, last = _streets(board, 2)
    state, _ = table(a=most, b=[last])
    assert bot_proposal(board, state, "a", set()) is None  # nobody to trade with
    assert bot_proposal(board, state, "a", {"b"}, {("b", frozenset([last]))}) is None  # asked before
    state.properties[last].owner = None
    assert bot_proposal(board, state, "a", {"b"}) is None  # still the bank's


def test_suggests_a_deal_both_sides_gain_the_same_from(table, board):
    *most, last = _streets(board, 2)
    state, _ = table(a=most, b=[last], rules=Rules(two_sided_trades=True))
    deal = suggest_trade(board, state, "a", last)
    check_trade(board, state, deal)
    assert deal.from_player == "a" and deal.to_player == "b" and deal.receive_squares == [last]
    assert deal.give_cash > _price(board, last)  # it completes a's group: not for its bare price
    gains = [trade_gain(board, state, deal, p) for p in "ab"]
    assert min(gains) > 0 and abs(gains[0] - gains[1]) <= 20  # the sums go in tens
    assert bot_accepts(board, state, deal, "b")
    # the reserve is only touched when nothing else suits both
    assert state.player("a").cash - deal.give_cash >= reserve(state)


def test_suggests_squares_when_cash_is_not_enough(table, board):
    x, y = _streets(board, 2), _streets(board, 3)
    state, _ = table(a=[*x[:-1], y[-1]], b=[*y[:-1], x[-1]])
    state.player("a").cash = 50
    deal = suggest_trade(board, state, "a", x[-1])
    assert deal.give_squares == [y[-1]] and deal.give_cash <= 50
    assert bot_accepts(board, state, deal, "b")


def test_suggests_nothing_without_a_fair_deal(table, board):
    *most, last = _streets(board, 2)
    state, _ = table(a=most, b=[last])
    assert suggest_trade(board, state, "a", most[0]) is None  # hers already
    assert suggest_trade(board, state, "a", _streets(board, 3)[0]) is None  # the bank's
    assert suggest_trade(board, state, "a", "nowhere") is None
    state.player("a").cash = 20
    assert suggest_trade(board, state, "a", last) is None  # nothing to pay it with


def test_deals_cannot_milk_a_bot_in_circles(table, board):
    """Selling a street to a bot and buying it back always costs money."""
    street = _streets(board, 2)[0]
    state, dice = table(a=[street])
    price = _price(board, street)
    sold = max(c for c in range(0, price + 50, 5) if bot_accepts(board, state, _offer(give_squares=[street], receive_cash=c), "b"))
    state.properties[street].owner = "b"
    back = min(c for c in range(0, price + 100, 5) if bot_accepts(board, state, _offer(give_cash=c, receive_squares=[street]), "b"))
    assert back > sold
