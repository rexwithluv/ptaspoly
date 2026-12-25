"""Leaving jail on the BoyBerry you may run into somebody: a tip from the bank and maybe a drink in
hand, which halves the next rent (Board.encounter)."""

from collections import Counter

import pytest

from ptaspoly_engine import (
    Action,
    ActionType,
    FixedDice,
    Phase,
    Rules,
    SeededDice,
    apply_action,
    check_invariants,
    load_board,
    new_game,
)

from .conftest import CONFIG_DIR

BAR = load_board(CONFIG_DIR, "boyberry")


class Meets(FixedDice):
    """Runs into them always, with this tip, and with a drink or without."""

    def __init__(self, rolls=(), tip=100, drink=True) -> None:
        super().__init__(rolls)
        self.tip, self.drink = str(tip), drink

    def shuffle(self, items):
        if "met" in items:
            return ["met"]
        if "drink" in items:
            return ["drink" if self.drink else "no"]
        return [self.tip] if self.tip in items else list(items)


def jailed(dice, board=BAR, **rules):
    state = new_game(board, ["a", "b", "c"], Rules(**rules), dice).state
    a = state.players[0]
    a.position, a.in_jail = board.jail_index, True
    state.phase = Phase.IN_JAIL
    return state


def act(state, dice, kind, board=BAR, player="a", **more):
    return apply_action(board, state, Action(type=kind, player=player, **more), dice)


def event(result, kind):
    return next((e for e in result.events if e.kind == kind), None)


@pytest.mark.parametrize("way", ["fine", "card", "doubles", "forced_fine"])
def test_every_way_out_counts(way):
    dice = Meets([(2, 2)] if way == "doubles" else [(1, 2)])
    state = jailed(dice)
    a = state.players[0]
    if way == "card":
        a.jail_cards.append(next(c.id for d in BAR.decks.values() for c in d.cards if c.effect.type == "get_out_card"))
    if way == "forced_fine":
        a.jail_attempts = state.rules.max_jail_attempts - 1
    kind = {"fine": ActionType.PAY_JAIL_FINE, "card": ActionType.USE_JAIL_CARD}.get(way, ActionType.ROLL)
    result = act(state, dice, kind)
    assert event(result, "left_jail").data["method"] == way
    assert event(result, "jail_encounter").data == {"tip": 100, "drink": True}
    kinds = [e.kind for e in result.events]
    assert kinds.index("jail_encounter") == kinds.index("left_jail") + 1
    assert result.state.drinks == ["a"] and not check_invariants(BAR, result.state)


def test_the_bank_pays_the_tip():
    dice = Meets(tip=500, drink=False)
    state = jailed(dice)
    s = act(state, dice, ActionType.PAY_JAIL_FINE).state
    assert s.players[0].cash == 1500 - 50 + 500 and s.drinks == []
    assert [p.cash for p in s.players[1:]] == [1500, 1500]


def test_nobody_there():
    dice = FixedDice([])  # does not shuffle: "no" comes first
    result = act(jailed(dice), dice, ActionType.PAY_JAIL_FINE)
    assert event(result, "jail_encounter") is None and result.state.players[0].cash == 1450


def test_only_on_that_board():
    for name in ("default", "usc"):
        board, dice = load_board(CONFIG_DIR, name), Meets()
        assert board.encounter is None
        result = act(jailed(dice, board), dice, ActionType.PAY_JAIL_FINE, board)
        assert event(result, "jail_encounter") is None and result.state.players[0].cash == 1450


def test_one_drink_at_a_time():
    dice = Meets()
    state = jailed(dice)
    state.drinks = ["a"]
    result = act(state, dice, ActionType.PAY_JAIL_FINE)
    assert event(result, "jail_encounter").data == {"tip": 100, "drink": False} and result.state.drinks == ["a"]


def lands_on(square, dice_total=3, drinks=("a",), cash=1500, level=0, **rules):
    dice = FixedDice([(1, dice_total - 1)])
    state = new_game(BAR, ["a", "b", "c"], Rules(**rules), dice).state
    state.players[0].position, state.players[0].cash = (BAR.index_of(square) - dice_total) % BAR.size, cash
    state.properties[square].owner, state.properties[square].level = "b", level
    state.drinks = list(drinks)
    if level:
        state.houses_left -= level
    return state, dice


@pytest.mark.parametrize("square, rent", [("s14", 18), ("t02", 25), ("u01", 12), ("s05", 9)])
def test_half_the_next_rent_and_only_the_next(square, rent):
    state, dice = lands_on(square)
    result = act(state, dice, ActionType.ROLL)
    half = rent // 2
    assert event(result, "drink_used").data == {"square": square, "rent": rent, "saved": rent - half}
    assert event(result, "paid").data["amount"] == half
    assert result.state.drinks == [] and result.state.players[1].cash == 1500 + half
    # the next one, in full
    state.drinks = []
    assert event(act(state, FixedDice([(1, 2)]), ActionType.ROLL), "paid").data["amount"] == rent


def test_the_debt_is_already_half():
    state, dice = lands_on("s14", cash=10, level=3)  # 685
    state.properties["s18"].owner = state.properties["s19"].owner = state.properties["s15"].owner = "a"
    result = act(state, dice, ActionType.ROLL)
    assert event(result, "debt_pending").data["amount"] == 342
    assert result.state.debt.amount == 342 and result.state.drinks == []


def test_going_broke_drops_it():
    state, dice = lands_on("s14", drinks=("a", "c"))
    s = act(state, dice, ActionType.RESIGN).state
    assert s.drinks == ["c"] and not check_invariants(BAR, s)


def test_how_often():
    """One time in ten, the tips as they say, and a drink half the times."""
    dice, tips, n = SeededDice(7), Counter(), 20_000
    state, drinks = jailed(FixedDice([])), 0
    for _ in range(n):
        met = event(act(state, dice, ActionType.PAY_JAIL_FINE), "jail_encounter")
        if met:
            tips[met.data["tip"]] += 1
            drinks += met.data["drink"]
    met = tips.total()
    assert met / n == pytest.approx(0.1, abs=0.01)
    assert drinks / met == pytest.approx(0.5, abs=0.05)
    assert [tips[t] / met for t in (50, 100, 200, 500)] == pytest.approx([0.45, 0.30, 0.20, 0.05], abs=0.04)
