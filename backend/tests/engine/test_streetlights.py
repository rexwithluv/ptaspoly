"""«Noche de farolas» (optional rule): once per game, a debt that would bankrupt you sends you to
pick one of three streetlights instead. Two clients pay it (a generous one with a tip), one gives
you a beating and you go bankrupt anyway."""

from collections import Counter

import pytest

from ptaspoly_engine import (
    Action,
    ActionType,
    FixedDice,
    InvalidAction,
    Phase,
    Rules,
    allowed_actions,
    apply_action,
)
from ptaspoly_engine.engine import STREETLIGHT_OUTCOMES, STREETLIGHT_TIPS


def roll(board, state, dice, player="a"):
    return apply_action(board, state, Action(type=ActionType.ROLL, player=player), dice)


def pick(board, state, dice, choice, player="a"):
    return apply_action(board, state, Action(type=ActionType.PICK_STREETLIGHT, player=player, choice=choice), dice)


def broke_on_the_tax(game, streetlights=True):
    """A has 10 ptas and nothing to sell, and is about to land on the 200 ptas tax (square 4)."""
    state, dice = game(rules=Rules(streetlights=streetlights), rolls=[(1, 3)])
    state.players[0].cash = 10
    return state, dice


def test_off_by_default_bankrupt_as_before(board, game):
    state, dice = broke_on_the_tax(game, streetlights=False)
    s = roll(board, state, dice).state
    assert s.players[0].bankrupt


def test_offered_instead_of_bankruptcy(board, game):
    state, dice = broke_on_the_tax(game)
    result = roll(board, state, dice)
    s = result.state
    assert s.phase == Phase.STREETLIGHTS and not s.players[0].bankrupt
    offered = next(e for e in result.events if e.kind == "streetlights_offered")
    assert offered.data["amount"] == 200 and offered.data["missing"] == 190
    assert allowed_actions(board, s, "a") == ["pick_streetlight"]
    with pytest.raises(InvalidAction):
        apply_action(board, s, Action(type=ActionType.END_TURN, player="a"), dice)


def test_generous_client_pays_and_tips(board, game):
    state, dice = broke_on_the_tax(game)
    s = roll(board, state, dice).state
    # FixedDice does not shuffle: streetlight 0 hides the generous client, and the tip is the first of the draw
    result = pick(board, s, dice, 0)
    picked = next(e for e in result.events if e.kind == "streetlights_picked")
    assert picked.data["outcome"] == "generous" and picked.data["tip"] == STREETLIGHT_TIPS[0]
    after = result.state
    assert after.players[0].cash == STREETLIGHT_TIPS[0] and not after.players[0].bankrupt
    assert after.phase == Phase.MANAGE and after.debt is None


def test_fair_client_pays_exactly(board, game):
    state, dice = broke_on_the_tax(game)
    after = pick(board, roll(board, state, dice).state, dice, 1).state
    assert after.players[0].cash == 0 and not after.players[0].bankrupt and after.phase == Phase.MANAGE


def test_beating_means_bankruptcy_explained(board, game):
    state, dice = broke_on_the_tax(game)
    result = pick(board, roll(board, state, dice).state, dice, 2)
    assert result.state.players[0].bankrupt
    bankrupt = next(e for e in result.events if e.kind == "bankrupt")
    assert bankrupt.data["streetlights"] is True and bankrupt.data["owed"] == 200
    assert result.state.current_player.id == "b"


def test_only_once_per_game(board, game):
    state, dice = broke_on_the_tax(game)
    s = pick(board, roll(board, state, dice).state, dice, 1).state  # saved, with 0 ptas
    assert s.streetlights_used == ["a"]
    s = apply_action(board, s, Action(type=ActionType.END_TURN, player="a"), dice).state
    # back to A, broke again: this time there is no night out
    s.current = 0
    s.phase = Phase.AWAITING_ROLL
    s.players[0].position = 0
    dice.push((1, 3))
    after = roll(board, s, dice).state
    assert after.players[0].bankrupt


def test_not_when_selling_would_pay(board, game):
    state, dice = broke_on_the_tax(game)
    state.properties["s22"].owner = "a"  # something worth mortgaging for the 200
    s = roll(board, state, dice).state
    assert s.phase == Phase.RAISING_FUNDS


def test_a_timeout_picks_a_streetlight(board, game):
    state, dice = broke_on_the_tax(game)
    s = roll(board, state, dice).state
    result = apply_action(board, s, Action(type=ActionType.TIMEOUT, player="a"), dice)
    assert any(e.kind == "streetlights_picked" for e in result.events)
    assert result.state.current_player.id == "b"


def test_a_streetlight_has_to_be_chosen(board, game):
    state, dice = broke_on_the_tax(game)
    s = roll(board, state, dice).state
    with pytest.raises(InvalidAction):
        apply_action(board, s, Action(type=ActionType.PICK_STREETLIGHT, player="a"), dice)
    with pytest.raises(ValueError):
        Action(type=ActionType.PICK_STREETLIGHT, player="a", choice=3)


def test_the_draws():
    assert sorted(STREETLIGHT_OUTCOMES) == ["beaten", "fair", "generous"]
    tips = Counter(STREETLIGHT_TIPS)
    assert sum(tips.values()) == 50
    # 500 the usual one, 100 and 1000 not so usual, 1500 rare, 2500 (a VIP) very rare
    assert {t: n * 2 for t, n in tips.items()} == {100: 20, 500: 50, 1000: 20, 1500: 8, 2500: 2}


def test_fixed_dice_is_deterministic():
    assert FixedDice([]).shuffle(list(STREETLIGHT_OUTCOMES)) == list(STREETLIGHT_OUTCOMES)
