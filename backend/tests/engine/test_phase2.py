"""Phase 2 rules: auctions, trades, manual debts and off-turn management."""

import os
import random

import pytest

from ptaspoly_engine import (
    SYSTEM_PLAYER,
    Action,
    ActionType,
    Bid,
    InvalidAction,
    Phase,
    Rules,
    SeededDice,
    TradeOffer,
    allowed_actions,
    apply_action,
    new_game,
    square_actions,
)
from ptaspoly_engine.state import HOTEL_LEVEL


def act(board, state, dice, player, type_, **kw):
    return apply_action(board, state, Action(type=ActionType(type_), player=player, **kw), dice)


def kinds(result):
    return [e.kind for e in result.events]


def resolve(board, state, dice, key, bids):
    return act(board, state, dice, SYSTEM_PLAYER, "resolve_auction", auction=key,
               bids=[Bid(player=p, amount=a, order=i) for i, (p, a) in enumerate(bids)])


# ------------------------------------------------------------------ auctions


def test_decline_opens_auction_and_turn_continues(board, game):
    state, dice = game(rolls=[(2, 4)])
    s = act(board, state, dice, "a", "roll").state
    r = act(board, s, dice, "a", "decline")
    assert "auction_opened" in kinds(r)
    s = r.state
    assert s.phase == Phase.MANAGE
    assert list(s.auctions.values())[0].square == "s03"


def test_auctions_can_be_disabled(board, game):
    state, dice = game(rules=Rules(auction_mode="off"), rolls=[(2, 4)])
    s = act(board, state, dice, "a", "roll").state
    s = act(board, s, dice, "a", "decline").state
    assert s.auctions == {}


def test_cannot_afford_opens_auction(board, game):
    state, dice = game(rolls=[(2, 4)])
    state.players[0].cash = 50
    r = act(board, state, dice, "a", "roll")
    assert "cannot_afford" in kinds(r) and "auction_opened" in kinds(r)


def test_landing_on_square_in_auction_offers_no_purchase(board, game):
    state, dice = game(rolls=[(2, 4), (2, 4)])
    s = act(board, state, dice, "a", "roll").state
    s = act(board, s, dice, "a", "decline").state
    s = act(board, s, dice, "a", "end_turn").state
    r = act(board, s, dice, "b", "roll")
    assert "square_in_auction" in kinds(r)
    assert r.state.phase == Phase.MANAGE and r.state.pending_buy is None


def _open(board, game):
    state, dice = game(rolls=[(2, 4)])
    s = act(board, state, dice, "a", "roll").state
    s = act(board, s, dice, "a", "decline").state
    return s, dice, next(iter(s.auctions))


def test_highest_bid_wins_and_pays(board, game):
    s, dice, key = _open(board, game)
    r = resolve(board, s, dice, key, [("b", 120), ("c", 150), ("a", 90)])
    s = r.state
    assert s.properties["s03"].owner == "c" and s.player("c").cash == 1500 - 150
    won = next(e for e in r.events if e.kind == "auction_won")
    assert won.data["price"] == 150 and [b["amount"] for b in won.data["bids"]] == [150, 120, 90]
    assert s.auctions == {}


def test_tie_goes_to_earliest_bid(board, game):
    s, dice, key = _open(board, game)
    s = resolve(board, s, dice, key, [("c", 100), ("b", 100)]).state
    assert s.properties["s03"].owner == "c"


def test_winner_who_cannot_pay_is_skipped(board, game):
    s, dice, key = _open(board, game)
    s.player("c").cash = 20
    s = resolve(board, s, dice, key, [("c", 300), ("b", 60)]).state
    assert s.properties["s03"].owner == "b" and s.player("b").cash == 1440


def test_no_valid_bids_means_no_sale(board, game):
    s, dice, key = _open(board, game)
    r = resolve(board, s, dice, key, [("b", 5)])  # below the minimum bid
    assert "auction_no_sale" in kinds(r) and r.state.properties["s03"].owner is None


def test_only_the_system_resolves_auctions(board, game):
    s, dice, key = _open(board, game)
    with pytest.raises(InvalidAction):
        act(board, s, dice, "a", "resolve_auction", auction=key, bids=[])
    with pytest.raises(InvalidAction) as exc:
        resolve(board, s, dice, "nope", [])
    assert exc.value.code == "unknown_auction"


# ------------------------------------------------------------------ trades


def trade(board, state, dice, accepter="b", **offer):
    return act(board, state, dice, accepter, "execute_trade", trade=TradeOffer(**offer))


def test_trade_swaps_squares_cash_and_cards(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.properties["s05"].owner = "b"
    state.players[0].jail_cards = ["ch_out"]
    r = trade(board, state, dice, from_player="a", to_player="b", give_squares=["s01"], give_cash=100,
              give_jail_cards=1, receive_squares=["s05"])
    s = r.state
    assert s.properties["s01"].owner == "b" and s.properties["s05"].owner == "a"
    assert s.player("a").cash == 1400 and s.player("b").cash == 1600
    assert s.player("b").jail_cards == ["ch_out"] and s.player("a").jail_cards == []
    assert "trade_executed" in kinds(r)


def test_trades_work_off_turn_but_only_the_recipient_accepts(board, game):
    state, dice = game()
    state.properties["s01"].owner = "b"
    s = trade(board, state, dice, accepter="c", from_player="b", to_player="c", give_squares=["s01"],
              receive_cash=80).state
    assert s.properties["s01"].owner == "c" and s.current_player.id == "a"
    with pytest.raises(InvalidAction) as exc:
        trade(board, state, dice, accepter="b", from_player="b", to_player="c", give_squares=["s01"])
    assert exc.value.code == "not_trade_recipient"


@pytest.mark.parametrize(
    "setup,offer,code",
    [
        ({}, {"give_squares": ["s01"]}, "trade_not_owner"),
        ({"s01": "a", "s02": "a", "lvl": "s02"}, {"give_squares": ["s01"]}, "group_has_buildings"),
        ({}, {"give_cash": 5000}, "trade_insufficient_funds"),
        ({}, {}, "trade_empty"),
        ({}, {"give_jail_cards": 1}, "trade_no_jail_card"),
    ],
)
def test_invalid_trades(board, game, setup, offer, code):
    state, dice = game()
    for sid, owner in setup.items():
        if sid != "lvl":
            state.properties[sid].owner = owner
    if "lvl" in setup:
        state.properties[setup["lvl"]].level = 1
    with pytest.raises(InvalidAction) as exc:
        trade(board, state, dice, from_player="a", to_player="b", **offer)
    assert exc.value.code == code


def test_receiving_mortgaged_property_costs_interest(board, game):
    state, dice = game()
    state.properties["s22"].owner = "a"
    state.properties["s22"].mortgaged = True  # mortgage 205 -> interest 21
    r = trade(board, state, dice, from_player="a", to_player="b", give_squares=["s22"], receive_cash=10)
    assert r.state.player("b").cash == 1500 - 10 - 21
    assert "mortgage_interest_paid" in kinds(r)


def test_trade_rejected_if_interest_unaffordable(board, game):
    state, dice = game()
    state.properties["s22"].owner = "a"
    state.properties["s22"].mortgaged = True
    state.players[1].cash = 10
    with pytest.raises(InvalidAction) as exc:
        trade(board, state, dice, from_player="a", to_player="b", give_squares=["s22"])
    assert exc.value.code == "trade_cannot_pay_interest"


# ------------------------------------------------------------------ manual debts


def _in_debt(board, game, rolls=((2, 4),)):
    state, dice = game(rolls=list(rolls))
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    state.properties["s03"].level = 3  # rent 305
    state.players[0].cash = 100
    state.properties["s21"].owner = "a"  # mortgage value 180
    state.properties["s09"].owner = "a"  # 95
    return act(board, state, dice, "a", "roll"), dice


def test_rent_without_cash_lets_you_choose_what_to_sell(board, game):
    r, dice = _in_debt(board, game)
    s = r.state
    assert s.phase == Phase.RAISING_FUNDS and s.debt.amount == 305 and s.debt.creditor == "b"
    assert "debt_pending" in kinds(r)
    assert set(allowed_actions(board, s, "a")) == {"auto_liquidate", "sell_building", "mortgage", "resign"}
    with pytest.raises(InvalidAction):
        act(board, s, dice, "a", "end_turn")
    s = act(board, s, dice, "a", "mortgage", square="s21").state
    s = act(board, s, dice, "a", "mortgage", square="s09").state
    assert "pay_debt" in allowed_actions(board, s, "a")
    s = act(board, s, dice, "a", "pay_debt").state
    assert s.debt is None and s.phase == Phase.MANAGE
    assert s.player("a").cash == 100 + 180 + 95 - 305 and s.player("b").cash == 1500 + 305


def test_auto_liquidate_pays_the_debt(board, game):
    r, dice = _in_debt(board, game)
    s = act(board, r.state, dice, "a", "auto_liquidate").state
    assert s.debt is None and not s.player("a").bankrupt and s.player("b").cash == 1805


def test_timeout_while_raising_funds_liquidates_and_passes_turn(board, game):
    r, dice = _in_debt(board, game)
    s = act(board, r.state, dice, "a", "timeout").state
    assert s.current_player.id == "b" and s.player("b").cash == 1805 and s.debt is None


def test_debt_you_cannot_cover_is_immediate_bankruptcy(board, game):
    state, dice = game(rolls=[(2, 4)])
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    state.properties["s03"].level = 5
    state.players[0].cash = 10
    state.properties["s09"].owner = "a"  # mortgage value 95
    r = act(board, state, dice, "a", "roll")
    s = r.state
    assert s.player("a").bankrupt and s.debt is None
    # the event says why: what was owed and what everything sold and mortgaged came to
    bankrupt = next(e for e in r.events if e.kind == "bankrupt")
    rent = board.square("s03").rents[5]
    assert bankrupt.data["owed"] == rent and bankrupt.data["reason"] == "rent"
    assert bankrupt.data["had"] == 10 + 95 < rent
    assert bankrupt.data["creditor"] == "b" and bankrupt.data["cash_transferred"] == 10 + 95


def test_debt_after_doubles_keeps_extra_roll(board, game):
    r, dice = _in_debt(board, game, rolls=[(3, 3)])  # 6 -> s03 with doubles
    s = act(board, r.state, dice, "a", "auto_liquidate").state
    assert s.phase == Phase.AWAITING_ROLL


def test_trading_while_in_debt_is_blocked(board, game):
    r, dice = _in_debt(board, game)
    with pytest.raises(InvalidAction) as exc:
        trade(board, r.state, dice, from_player="a", to_player="b", give_squares=["s21"])
    assert exc.value.code == "player_in_debt"


# ------------------------------------------------------------------ off-turn management


def test_off_turn_build_and_mortgage(board, game):
    state, dice = game()
    state.properties["s01"].owner = "b"
    state.properties["s02"].owner = "b"
    state.properties["s09"].owner = "c"
    s = act(board, state, dice, "b", "build", square="s01").state
    assert s.properties["s01"].level == 1 and s.current_player.id == "a"
    s = act(board, s, dice, "c", "mortgage", square="s09").state
    assert s.properties["s09"].mortgaged


def test_off_turn_management_can_be_disabled(board, game):
    state, dice = game(rules=Rules(off_turn_management=False))
    state.properties["s09"].owner = "c"
    with pytest.raises(InvalidAction) as exc:
        act(board, state, dice, "c", "mortgage", square="s09")
    assert exc.value.code == "not_your_turn"


def test_square_actions_lists_only_valid_moves(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.properties["s02"].owner = "a"
    state.properties["s02"].level = 1
    sa = square_actions(board, state, "a")
    assert sa["s01"] == ["build"]  # cannot mortgage: group has buildings
    assert set(sa["s02"]) == {"sell_building"}


def test_bankruptcy_heir_pays_interest_on_mortgaged_properties(board, game):
    state, dice = game(rolls=[(2, 4)])
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    state.properties["s03"].level = HOTEL_LEVEL
    state.players[0].cash = 0
    state.properties["s22"].owner = "a"
    state.properties["s22"].mortgaged = True
    r = act(board, state, dice, "a", "roll")
    s = r.state
    assert s.player("a").bankrupt and s.properties["s22"].owner == "b"
    assert "mortgage_interest_paid" in kinds(r)


# ------------------------------------------------------------------ simulation


@pytest.mark.parametrize("seed", range(max(10, int(os.environ.get("PTASPOLY_SIM_SEEDS", "120")) // 2)))
def test_random_games_with_trades_and_auctions(board, seed):
    rng = random.Random(seed)
    dice = SeededDice(seed)
    state = new_game(board, [f"p{i}" for i in range(rng.randint(2, 5))], Rules(max_rounds=50), dice).state
    for _ in range(8000):  # 50 rounds can take a little over 4000 moves, most of them refused
        if state.finished:
            break
        actor = rng.choice(state.active_players())
        roll = rng.random()
        try:
            if roll < 0.08 and state.auctions:
                key = rng.choice(list(state.auctions))
                bids = [Bid(player=p.id, amount=rng.randint(0, 400), order=i)
                        for i, p in enumerate(state.active_players()) if rng.random() < 0.7]
                action = Action(type=ActionType.RESOLVE_AUCTION, player=SYSTEM_PLAYER, auction=key, bids=bids)
            elif roll < 0.14:
                others = [p for p in state.active_players() if p.id != actor.id]
                if not others:
                    continue
                other = rng.choice(others)
                mine, theirs = state.owned_by(actor.id), state.owned_by(other.id)
                offer = TradeOffer(
                    from_player=actor.id, to_player=other.id,
                    give_squares=rng.sample(mine, k=min(len(mine), rng.randint(0, 2))),
                    receive_squares=rng.sample(theirs, k=min(len(theirs), rng.randint(0, 2))),
                    give_cash=rng.choice([0, 0, 50, 200]),
                )
                action = Action(type=ActionType.EXECUTE_TRADE, player=other.id, trade=offer)
            else:
                pid = state.current_player.id if rng.random() < 0.85 else actor.id
                options = [o for o in allowed_actions(board, state, pid) if o not in ("resign", "build_group")]
                if not options:
                    continue
                choice = rng.choice(options)
                group = choice == "build" and rng.random() < 0.5  # the whole group: another way to build
                square = None
                if choice in ("build", "sell_building", "mortgage", "unmortgage"):
                    owned = state.owned_by(pid)
                    if not owned:
                        continue
                    square = rng.choice(owned)
                action = Action(type=ActionType("build_group" if group and square else choice), player=pid, square=square)
            state = apply_action(board, state, action, dice).state
        except InvalidAction:
            continue
        # invariants
        assert all(p.cash >= 0 for p in state.players)
        for sid in state.auctioned_squares():
            assert state.properties[sid].owner is None
        assert (state.debt is not None) == (state.phase == Phase.RAISING_FUNDS)
        for prop in state.properties.values():
            if prop.owner:
                assert not state.player(prop.owner).bankrupt
    assert state.finished


def test_two_sided_trades_turn_gifts_down(board, game):
    """New games ask for something from each side; games saved before keep allowing gifts."""
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.rules.two_sided_trades = True
    for offer in ({"give_squares": ["s01"]}, {"receive_cash": 50}, {"give_cash": 10}):
        with pytest.raises(InvalidAction) as exc:
            trade(board, state, dice, from_player="a", to_player="b", **offer)
        assert exc.value.code == "trade_one_sided"
    s = trade(board, state, dice, from_player="a", to_player="b", give_squares=["s01"], receive_cash=1).state
    assert s.properties["s01"].owner == "b"
    state.rules.two_sided_trades = False
    assert trade(board, state, dice, from_player="a", to_player="b", give_squares=["s01"]).state.properties["s01"].owner == "b"
