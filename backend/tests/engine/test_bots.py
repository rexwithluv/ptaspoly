"""Bots (#250): the steps they choose, and whole games played only by them."""

from collections import Counter

import pytest

from ptaspoly_engine import (
    SYSTEM_PLAYER,
    Action,
    ActionType,
    Bid,
    FixedDice,
    Rules,
    SeededDice,
    apply_action,
    bot_accepts,
    bot_action,
    bot_bid,
    bot_proposal,
    invariants,
    list_boards,
    load_board,
    new_game,
    prudent_action,
)
from ptaspoly_engine.bots import reserve
from ptaspoly_engine.state import DebtState, Phase, PrayerState

from .conftest import CONFIG_DIR


def test_not_its_turn_nothing_to_do(game, board):
    state, dice = game()
    assert bot_action(board, state, "b", dice) is None
    assert bot_action(board, state, "a", dice).type == ActionType.ROLL


def test_buys_when_it_keeps_its_reserve(game, board):
    state, dice = game(rolls=[(1, 2)])  # a lands on s02 (80)
    state = apply_action(board, state, Action(type=ActionType.ROLL, player="a"), dice).state
    assert state.phase == Phase.AWAITING_BUY
    assert bot_action(board, state, "a", dice).type == ActionType.BUY
    state.players[0].cash = reserve(state) + 79  # buying would eat into the reserve
    assert bot_action(board, state, "a", dice).type == ActionType.DECLINE


def test_pays_a_debt_itself_when_it_has_the_cash(game, board):
    state, dice = game()
    state.phase = Phase.RAISING_FUNDS
    state.debt = DebtState(amount=100, creditor="b", reason="rent", square="s01")
    assert bot_action(board, state, "a", dice).type == ActionType.PAY_DEBT
    state.players[0].cash = 50
    assert bot_action(board, state, "a", dice).type == ActionType.AUTO_LIQUIDATE


def test_otherwise_it_does_what_play_for_me_does(game, board):
    state, dice = game()
    for phase in (Phase.MANAGE, Phase.AWAITING_ROLL):
        state.phase = phase
        assert bot_action(board, state, "a", dice) == prudent_action(state, dice)


def _owning(game, board, rules=None, cash=1500, **owned):
    """The bot «a» ready to end its turn, with whole groups or squares of its own."""
    state, dice = game(rules=rules)
    state.phase = Phase.MANAGE
    state.players[0].cash = cash
    for sid in owned.get("squares", ()):
        state.properties[sid].owner = "a"
    return state, dice


def _manage(board, state, dice):
    """Everything the bot does before it ends its turn."""
    steps = []
    while (action := bot_action(board, state, "a", dice)).type != ActionType.END_TURN:
        state = apply_action(board, state, action, dice).state
        steps.append((action.type, action.square))
        assert state.players[0].cash >= reserve(state)
        assert len(steps) < 200
    return state, steps


def _group(board, n):
    return [s.id for s in board.group_streets(board.groups[n].id)]


def test_builds_evenly_down_to_its_reserve(game, board):
    group = _group(board, 1)
    state, dice = _owning(game, board, squares=group, cash=600)
    state, steps = _manage(board, state, dice)
    levels = [state.properties[s].level for s in group]
    assert {t for t, _ in steps} == {ActionType.BUILD} and max(levels) - min(levels) <= 1
    cost = board.groups[1].build_cost
    assert sum(levels) == min(15, (600 - reserve(state)) // cost)


def test_builds_where_the_rent_grows_most(game, board):
    cheap, dear = _group(board, 0), _group(board, 4)
    state, dice = _owning(game, board, squares=cheap + dear)
    action = bot_action(board, state, "a", dice)
    gains = {s: (board.square(s).rents[1] - 2 * board.square(s).rents[0]) / board.group(board.square(s).group).build_cost
             for s in cheap + dear}
    assert action.type == ActionType.BUILD and gains[action.square] == max(gains.values())


def test_lifts_the_mortgage_of_a_whole_group_before_building(game, board):
    group = _group(board, 1)
    state, dice = _owning(game, board, squares=[*group, "s01"])
    state.properties[group[0]].mortgaged = state.properties["s01"].mortgaged = True
    state, steps = _manage(board, state, dice)
    assert steps[0] == (ActionType.UNMORTGAGE, group[0]) and steps[1][0] == ActionType.BUILD


def test_lifts_other_mortgages_only_with_what_is_left(game, board):
    state, dice = _owning(game, board, squares=["s01"], cash=1500)
    state.properties["s01"].mortgaged = True
    assert bot_action(board, state, "a", dice).type == ActionType.UNMORTGAGE
    state.players[0].cash = reserve(state) + 1
    assert bot_action(board, state, "a", dice).type == ActionType.END_TURN


def test_does_not_build_without_the_group_or_with_none_left(game, board):
    group = _group(board, 1)
    state, dice = _owning(game, board, squares=group[:-1])
    assert bot_action(board, state, "a", dice).type == ActionType.END_TURN
    state, dice = _owning(game, board, rules=Rules(limited_buildings=True), squares=group)
    state.houses_left = 0
    assert bot_action(board, state, "a", dice).type == ActionType.END_TURN


def test_leaves_cruising_while_there_is_plenty_to_buy(game, board):
    state, dice = game()
    state.phase = Phase.IN_JAIL
    me = state.players[0]
    assert bot_action(board, state, "a", dice).type == ActionType.PAY_JAIL_FINE
    me.jail_cards = ["x"]
    assert bot_action(board, state, "a", dice).type == ActionType.USE_JAIL_CARD
    me.jail_cards, me.cash = [], reserve(state) + state.rules.jail_fine - 1
    assert bot_action(board, state, "a", dice).type == ActionType.ROLL
    me.cash, me.jail_cards = 1500, ["x"]
    for prop in state.properties.values():  # nothing left to buy: it is safer inside
        prop.owner = "b"
    assert bot_action(board, state, "a", dice).type == ActionType.ROLL


def test_prays_before_going_bankrupt(game, board):
    state, dice = game(rules=Rules(divine_pardon=True))
    debt = DebtState(amount=5000, creditor="b", reason="rent", square="s01")
    state.phase, state.debt = Phase.PRAYER, debt
    state.prayer = PrayerState(player="a", debt=debt, questions=["q1", "q2", "q3"])
    action = bot_action(board, state, "a", dice)
    assert action.type == ActionType.PRAY and len(action.answers) == 3
    state = apply_action(board, state, action, dice).state
    assert state.prayer.status == "praying" and state.prayers_used == ["a"]


def test_mortgages_loose_squares_only_to_complete_a_group(game, board):
    group = [s.id for s in board.group_streets(board.square("s02").group)]
    loose = [s.id for s in board.squares if s.ownable and s.group != board.square("s02").group][:2]

    def landing(owned, short):
        state, dice = game(rolls=[(1, 2)])
        for sid in owned:
            state.properties[sid].owner = "a"
        state = apply_action(board, state, Action(type=ActionType.ROLL, player="a"), dice).state
        state.players[0].cash = reserve(state) + 80 - short  # s02 costs 80
        return state, dice

    rest = [sid for sid in group if sid != "s02"]
    state, dice = landing(rest + loose, short=20)
    action = bot_action(board, state, "a", dice)
    assert action.type == ActionType.MORTGAGE and action.square in loose
    state = apply_action(board, state, action, dice).state
    assert bot_action(board, state, "a", dice).type == ActionType.BUY
    state, dice = landing(loose, short=20)  # it would not complete anything
    assert bot_action(board, state, "a", dice).type == ActionType.DECLINE
    state, dice = landing(rest + loose, short=2000)  # not even with everything mortgaged
    assert bot_action(board, state, "a", dice).type == ActionType.DECLINE


def _auction(game, board, **kw):
    """s02 (80) goes to auction; nobody owns anything yet."""
    state, dice = game(rolls=[(1, 2)], **kw)
    state = apply_action(board, state, Action(type=ActionType.ROLL, player="a"), dice).state
    state = apply_action(board, state, Action(type=ActionType.DECLINE, player="a"), dice).state
    return state, next(iter(state.auctions))


def test_a_bid_cannot_be_guessed(game, board):
    state, key = _auction(game, board)
    bids = {bot_bid(board, state, "b", key, SeededDice(seed)) for seed in range(40)}
    assert len(bids) > 3 and min(bids) >= 80 * 0.4


def test_bids_more_for_the_street_that_completes_a_group_its_own_or_a_rivals(game, board):
    state, key = _auction(game, board)

    def bids(player):
        return [bot_bid(board, state, player, key, SeededDice(seed)) for seed in range(40)]

    plain = max(bids("b"))
    for s in board.group_streets(board.square("s02").group):
        if s.id != "s02":
            state.properties[s.id].owner = "b"
    assert max(bids("b")) > max(bids("c")) > plain


def test_a_bid_keeps_the_reserve(game, board):
    state, key = _auction(game, board)
    dice = SeededDice(1)
    least = state.auctions[key].min_bid
    state.players[1].cash = reserve(state) + least
    assert bot_bid(board, state, "b", key, dice) == least
    state.players[1].cash = reserve(state) + least - 1
    assert bot_bid(board, state, "b", key, dice) is None
    assert bot_bid(board, state, "b", "a99", dice) is None
    state.players[2].bankrupt = True
    assert bot_bid(board, state, "c", key, dice) is None


def test_a_cheap_square_gets_at_least_the_minimum_bid(game, board):
    state, dice = game(rules=Rules(auction_min_bid=500), rolls=[(1, 2)])
    state = apply_action(board, state, Action(type=ActionType.ROLL, player="a"), dice).state
    state = apply_action(board, state, Action(type=ActionType.DECLINE, player="a"), dice).state
    assert bot_bid(board, state, "b", next(iter(state.auctions)), dice) == 500


def _play(board, state, dice):
    """A whole game of bots; returns the end and what happened in it."""
    kinds, deals = Counter(), 0
    for _ in range(20_000):
        if state.finished:
            break
        action = bot_action(board, state, state.current_player.id, dice)
        assert action is not None
        if action.type == ActionType.END_TURN and deals < 2:
            me = state.current_player.id
            if (deal := bot_proposal(board, state, me, {p.id for p in state.players if p.id != me})) is not None:
                assert all(bot_accepts(board, state, deal, p) for p in (deal.from_player, deal.to_player))
                action, deals = Action(type=ActionType.EXECUTE_TRADE, player=deal.to_player, trade=deal), deals + 1
        else:
            deals = 0
        result = apply_action(board, state, action, dice)  # never InvalidAction
        state = result.state
        kinds.update(e.kind for e in result.events)
        assert not invariants.check_invariants(board, state)
        for key in list(state.auctions):  # the server closes them once every bot has bid
            bids = [Bid(player=p.id, amount=amount, order=i) for i, p in enumerate(state.players)
                    if (amount := bot_bid(board, state, p.id, key, dice)) is not None]
            state = apply_action(board, state, Action(type=ActionType.RESOLVE_AUCTION, player=SYSTEM_PLAYER,
                                                      auction=key, bids=bids), dice).state
        if state.prayer is not None and state.prayer.status == "praying" and not state.finished:
            state = apply_action(board, state, Action(type=ActionType.RESOLVE_PRAYER, player=SYSTEM_PLAYER), dice).state
    assert state.finished
    return state, kinds


@pytest.mark.parametrize("board_id", list_boards(CONFIG_DIR))
@pytest.mark.parametrize("seed", range(6))
def test_bots_alone_finish_a_game(board_id, seed):
    """Bots only ever choose valid steps, and a game of bots ends (here, by rounds)."""
    board = load_board(CONFIG_DIR, board_id)
    dice = SeededDice(seed)
    rules = Rules(max_rounds=40, streetlights=seed % 2 == 0, divine_pardon=seed % 3 == 0)
    state = new_game(board, [f"p{i}" for i in range(2 + seed % 4)], rules, dice).state
    _, kinds = _play(board, state, dice)
    assert kinds["bought"] > 0


def test_bots_end_up_building(board):
    """They trade for the streets they lack, so in most games some bot builds."""
    built = traded = 0
    for seed in range(8):
        dice = SeededDice(seed)
        state = new_game(board, ["p0", "p1", "p2", "p3"], Rules(max_rounds=60), dice).state
        kinds = _play(board, state, dice)[1]
        built, traded = built + (kinds["built"] > 0), traded + (kinds["trade_executed"] > 0)
    assert built >= 6 and traded >= 6


def test_prudent_action_is_what_a_timeout_plays(game, board):
    """«Play for me» and the bots share the same steps: a timeout never buys."""
    state, dice = game(rolls=[(1, 2)])
    result = apply_action(board, state, Action(type=ActionType.TIMEOUT, player="a"), FixedDice([(1, 2)]))
    kinds = [e.kind for e in result.events]
    assert "declined" in kinds and "bought" not in kinds
