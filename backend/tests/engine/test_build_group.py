"""One level more in a whole group with a single action (#323): all the streets that are behind, or none."""

import pytest

from ptaspoly_engine import (
    Action,
    ActionType,
    InvalidAction,
    Phase,
    Rules,
    apply_action,
    check_invariants,
    group_builds,
)
from ptaspoly_engine.state import HOTEL_LEVEL

GROUP = ("s03", "s04", "s05")  # three streets, 50 ptas a house


def own(state, levels=(0, 0, 0), owner="a"):
    for sid, level in zip(GROUP, levels, strict=True):
        state.properties[sid].owner = owner
        state.properties[sid].level = level
        state.houses_left -= level if level < HOTEL_LEVEL else 0
        state.hotels_left -= level == HOTEL_LEVEL
    return state


def build(board, state, dice, player="a", square="s04"):
    return apply_action(board, state, Action(type=ActionType.BUILD_GROUP, player=player, square=square), dice)


def levels(state):
    return [state.properties[sid].level for sid in GROUP]


def test_one_house_in_every_street(board, game):
    state, dice = game()
    own(state)
    r = build(board, state, dice)
    assert levels(r.state) == [1, 1, 1] and r.state.player("a").cash == state.player("a").cash - 150
    assert [(e.kind, e.data) for e in r.events] == [
        ("group_built", {"group": "g2", "squares": list(GROUP), "level": 1, "cost": 150}),
    ]
    assert check_invariants(board, r.state) == []


@pytest.mark.parametrize(("before", "after", "cost"), [
    ((2, 1, 1), [2, 2, 2], 100), ((2, 2, 1), [2, 2, 2], 50), ((5, 4, 4), [5, 5, 5], 100),
])
def test_an_uneven_group_is_levelled(board, game, before, after, cost):
    state, dice = game()
    own(state, before)
    r = build(board, state, dice)
    assert levels(r.state) == after and r.events[0].data["cost"] == cost
    assert check_invariants(board, r.state) == []


def test_from_four_houses_to_the_hotel(board, game):
    state, dice = game(rules=Rules(limited_buildings=True))
    own(state, (4, 4, 4))
    houses, hotels = state.houses_left, state.hotels_left
    r = build(board, state, dice)
    assert levels(r.state) == [HOTEL_LEVEL] * 3
    assert (r.state.houses_left, r.state.hotels_left) == (houses + 12, hotels - 3)


def refused(board, state, dice, code, player="a"):
    before = state.model_dump()
    with pytest.raises(InvalidAction) as exc:
        build(board, state, dice, player)
    assert exc.value.code == code
    assert state.model_dump() == before


def test_money_for_only_some_of_them_builds_none(board, game):
    state, dice = game()
    own(state).player("a").cash = 149
    refused(board, state, dice, "insufficient_funds")
    assert group_builds(board, state, "a")["g2"] == {
        "squares": list(GROUP), "level": 1, "cost": 150, "missing": 1, "blocked": None,
    }


@pytest.mark.parametrize(("start", "left", "code"), [((0, 0, 0), "houses_left", "no_houses_left"), ((4, 4, 4), "hotels_left", "no_hotels_left")])
def test_buildings_for_only_some_of_them_builds_none(board, game, start, left, code):
    state, dice = game(rules=Rules(limited_buildings=True))
    own(state, start)
    setattr(state, left, 2)
    refused(board, state, dice, code)
    assert group_builds(board, state, "a")["g2"]["blocked"] == code


def test_the_same_limits_as_street_by_street(board, game):
    state, dice = game()
    own(state).properties["s05"].mortgaged = True
    refused(board, state, dice, "group_mortgaged")
    state.properties["s05"].mortgaged = False
    refused(board, state, dice, "not_owner", player="b")
    state.properties["s05"].owner = "b"
    refused(board, state, dice, "group_incomplete")
    own(state, (5, 5, 5))
    refused(board, state, dice, "max_level")
    assert group_builds(board, state, "a") == {}


def test_off_turn_only_if_the_rules_allow_it_and_never_in_debt(board, game):
    state, dice = game()
    own(state, owner="b")
    assert levels(build(board, state, dice, "b").state) == [1, 1, 1] and "g2" in group_builds(board, state, "b")
    state, dice = game(rules=Rules(off_turn_management=False))
    own(state, owner="b")
    refused(board, state, dice, "not_your_turn", player="b")
    assert group_builds(board, state, "b") == {}
    state, dice = game()
    own(state).phase = Phase.RAISING_FUNDS
    refused(board, state, dice, "wrong_phase")
    assert group_builds(board, state, "a") == {}


def test_same_result_as_one_by_one(board, game):
    state, dice = game()
    own(state, (1, 1, 1))
    one = state
    for sid in GROUP:
        one = apply_action(board, one, Action(type=ActionType.BUILD, player="a", square=sid), dice).state
    assert build(board, state, dice).state == one
