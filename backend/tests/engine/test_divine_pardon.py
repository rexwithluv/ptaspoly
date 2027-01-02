"""«Perdón divino» (optional rule): once per game, a debt that would bankrupt you lets you confess
(three situations, a good and a bad deed each) and pray. While you pray the others keep playing and
your turns are skipped; when the time is up (the server sends RESOLVE_PRAYER), God may listen and
the bank pays the debt. If not, the debt is charged again when your turn comes back."""

from collections import Counter

import pytest

from ptaspoly_engine import (
    SYSTEM_PLAYER,
    Action,
    ActionType,
    FixedDice,
    InvalidAction,
    Phase,
    Rules,
    allowed_actions,
    apply_action,
)
from ptaspoly_engine.engine import IDOLS, PRAYER_CHANCE, PRAYER_QUESTIONS


class SilentHeaven(FixedDice):
    """Fixed dice where God never listens (the prayer draw comes out «no»)."""

    def shuffle(self, items):
        return sorted(items) if "yes" in items else list(items)  # "no" < "yes"


def roll(board, state, dice, player="a"):
    return apply_action(board, state, Action(type=ActionType.ROLL, player=player), dice)


def act(board, state, dice, kind, player="a", **kw):
    return apply_action(board, state, Action(type=kind, player=player, **kw), dice)


def broke_on_the_tax(game, streetlights=False, divine_pardon=True, dice_cls=None):
    """A has 10 ptas and nothing to sell, and is about to land on the 200 ptas tax (square 4)."""
    state, dice = game(rules=Rules(divine_pardon=divine_pardon, streetlights=streetlights), rolls=[(1, 3)])
    if dice_cls:
        dice = dice_cls([(1, 3)])
    state.players[0].cash = 10
    return state, dice


def offered(board, game, **kw):
    state, dice = broke_on_the_tax(game, **kw)
    return roll(board, state, dice), dice


def confess(board, state, dice, answers=("good", "good", "bad")):
    return act(board, state, dice, ActionType.PRAY, answers=list(answers))


def resolve(board, state, dice):
    return apply_action(board, state, Action(type=ActionType.RESOLVE_PRAYER, player=SYSTEM_PLAYER), dice)


def test_off_by_default_bankrupt_as_before(board, game):
    state, dice = broke_on_the_tax(game, divine_pardon=False)
    assert roll(board, state, dice).state.players[0].bankrupt
    assert Rules().divine_pardon is False


def test_offered_with_three_situations(board, game):
    result, _ = offered(board, game)
    s = result.state
    assert s.phase == Phase.PRAYER and not s.players[0].bankrupt
    event = next(e for e in result.events if e.kind == "prayer_offered")
    assert event.data["amount"] == 200 and len(event.data["questions"]) == 3
    assert set(event.data["questions"]) <= set(PRAYER_QUESTIONS)
    assert s.prayer.player == "a" and s.prayer.status == "offered"
    assert allowed_actions(board, s, "a") == ["pray", "decline_prayer"]


def test_praying_skips_your_turns_and_holds_the_debt(board, game):
    result, dice = offered(board, game)
    result = confess(board, result.state, dice)
    s = result.state
    started = next(e for e in result.events if e.kind == "prayer_started")
    assert started.data["answers"] == ["good", "good", "bad"] and started.data["amount"] == 200
    assert s.prayer.status == "praying" and s.prayers_used == ["a"]
    assert s.players[0].cash == 10 and s.debt is None
    assert s.current_player.id == "b"
    # B and C play; A is skipped
    dice.push((1, 1), (2, 3))
    s = roll(board, s, dice, "b").state  # doubles: B rolls again
    s = roll(board, s, dice, "b").state
    while s.phase != Phase.MANAGE:
        s = act(board, s, dice, ActionType.DECLINE, "b").state
    s = act(board, s, dice, ActionType.END_TURN, "b").state
    assert s.current_player.id == "c"
    dice.push((2, 3))
    s = roll(board, s, dice, "c").state
    while s.phase != Phase.MANAGE:
        s = act(board, s, dice, ActionType.DECLINE, "c").state
    s = act(board, s, dice, ActionType.END_TURN, "c").state
    assert s.current_player.id == "b"


def test_a_heard_prayer_has_the_bank_pay(board, game):
    result, dice = offered(board, game)
    s = confess(board, result.state, dice).state
    result = resolve(board, s, dice)  # FixedDice does not shuffle: the draw comes out «yes»
    s = result.state
    assert any(e.kind == "prayer_answered" for e in result.events)
    assert s.prayer is None and s.players[0].cash == 10 and not s.players[0].bankrupt
    # back in the turn order
    s = act(board, s, dice, ActionType.END_TURN, "b").state if s.phase == Phase.MANAGE else s
    s.phase = Phase.MANAGE
    s = act(board, s, dice, ActionType.END_TURN, "b").state
    assert s.current_player.id == "c"
    s.phase = Phase.MANAGE
    assert act(board, s, dice, ActionType.END_TURN, "c").state.current_player.id == "a"


def test_a_heard_prayer_pays_the_creditor(board, game):
    state, dice = game(rules=Rules(divine_pardon=True), rolls=[(1, 2)])  # A lands on square 3 (B's)
    state.properties["s02"].owner = "b"
    state.players[0].cash = 0
    s = roll(board, state, dice).state
    assert s.phase == Phase.PRAYER and s.prayer.debt.creditor == "b"
    owed = s.prayer.debt.amount
    before = s.player("b").cash
    s = resolve(board, confess(board, s, dice).state, dice).state
    assert s.player("b").cash == before + owed


def test_an_unanswered_prayer_charges_the_debt_when_you_are_back(board, game):
    result, dice = offered(board, game, dice_cls=SilentHeaven)
    s = confess(board, result.state, dice).state
    result = resolve(board, s, dice)
    s = result.state
    assert any(e.kind == "prayer_unanswered" for e in result.events)
    assert s.prayer.status == "unanswered" and not s.players[0].bankrupt
    # B and C end their turns: when A is back, the 200 is charged and A, still broke, goes bankrupt
    s.phase = Phase.MANAGE
    s = act(board, s, dice, ActionType.END_TURN, "b").state
    s.phase = Phase.MANAGE
    result = act(board, s, dice, ActionType.END_TURN, "c")
    assert result.state.players[0].bankrupt and result.state.prayer is None
    assert result.state.current_player.id == "b"


def test_unanswered_but_rich_by_then_pays_and_plays(board, game):
    result, dice = offered(board, game, dice_cls=SilentHeaven)
    s = resolve(board, confess(board, result.state, dice).state, dice).state
    s.players[0].cash = 500  # rents came in meanwhile
    s.phase = Phase.MANAGE
    s = act(board, s, dice, ActionType.END_TURN, "b").state
    s.phase = Phase.MANAGE
    s = act(board, s, dice, ActionType.END_TURN, "c").state
    assert s.current_player.id == "a" and s.players[0].cash == 300
    assert s.phase == Phase.AWAITING_ROLL and s.prayer is None


def test_unanswered_and_then_the_streetlights(board, game):
    """The two rules are separate: a failed prayer can still end in a night out."""
    result, dice = offered(board, game, streetlights=True, dice_cls=SilentHeaven)
    assert result.state.phase == Phase.PRAYER  # the prayer comes first
    s = resolve(board, confess(board, result.state, dice).state, dice).state
    s.phase = Phase.MANAGE
    s = act(board, s, dice, ActionType.END_TURN, "b").state
    s.phase = Phase.MANAGE
    s = act(board, s, dice, ActionType.END_TURN, "c").state
    assert s.current_player.id == "a" and s.phase == Phase.STREETLIGHTS
    s = act(board, s, dice, ActionType.PICK_STREETLIGHT, choice=1).state  # the fair client pays
    assert s.phase == Phase.AWAITING_ROLL and s.players[0].cash == 0 and not s.players[0].bankrupt
    assert s.prayer is None


def test_declining_goes_on_as_usual(board, game):
    result, dice = offered(board, game)
    result = act(board, result.state, dice, ActionType.DECLINE_PRAYER)
    assert any(e.kind == "prayer_declined" for e in result.events)
    assert result.state.players[0].bankrupt and result.state.prayers_used == []


def test_declining_then_the_streetlights(board, game):
    result, dice = offered(board, game, streetlights=True)
    s = act(board, result.state, dice, ActionType.DECLINE_PRAYER).state
    assert s.phase == Phase.STREETLIGHTS and s.prayer is None


def test_a_timeout_declines(board, game):
    result, dice = offered(board, game)
    result = act(board, result.state, dice, ActionType.TIMEOUT)
    assert any(e.kind == "prayer_declined" for e in result.events)
    assert result.state.current_player.id == "b"


def test_only_once_per_game(board, game):
    result, dice = offered(board, game)
    s = resolve(board, confess(board, result.state, dice).state, dice).state
    s.current, s.phase = 0, Phase.AWAITING_ROLL
    s.players[0].position = 0
    dice.push((1, 3))
    assert roll(board, s, dice).state.players[0].bankrupt


def test_the_whole_confession_is_needed(board, game):
    result, dice = offered(board, game)
    with pytest.raises(InvalidAction):
        confess(board, result.state, dice, answers=("good",))
    with pytest.raises(ValueError):
        Action(type=ActionType.PRAY, player="a", answers=["maybe"])


def test_only_the_system_resolves(board, game):
    result, dice = offered(board, game)
    s = confess(board, result.state, dice).state
    with pytest.raises(InvalidAction):
        apply_action(board, s, Action(type=ActionType.RESOLVE_PRAYER, player="b"), dice)
    with pytest.raises(InvalidAction):
        resolve(board, result.state, dice)  # not praying yet


def test_resigning_while_praying(board, game):
    result, dice = offered(board, game)
    s = confess(board, result.state, dice).state
    s = act(board, s, dice, ActionType.RESIGN, "a").state
    assert s.prayer is None and s.players[0].bankrupt


def test_the_odds_grow_with_good_deeds():
    assert list(PRAYER_CHANCE) == sorted(PRAYER_CHANCE) and len(PRAYER_CHANCE) == 4
    assert len(PRAYER_QUESTIONS) == len(set(PRAYER_QUESTIONS)) >= 6
    assert Counter(PRAYER_CHANCE)  # 1, 3, 5, 7 out of 10


def only_two(state, rule=True):
    state.rules.prayer_at_once_for_two = rule
    state.player("c").bankrupt = True
    return state


@pytest.mark.parametrize("dice_cls, kind", [(None, "prayer_answered"), (SilentHeaven, "prayer_unanswered")])
def test_with_two_left_god_answers_at_once(board, game, dice_cls, kind):
    """No wait: praying skips turns, so the other one would play alone meanwhile."""
    result, dice = offered(board, game, dice_cls=dice_cls)
    result = confess(board, only_two(result.state), dice)
    kinds = [e.kind for e in result.events]
    assert kinds == ["prayer_started", "turn_started", kind]
    assert result.events[-1].data["at_once"] is True
    s = result.state
    assert s.current_player.id == "b" and (s.prayer is None or s.prayer.status == "unanswered")
    s.phase = Phase.MANAGE
    back = act(board, s, dice, ActionType.END_TURN, "b")
    assert back.state.players[0].bankrupt is (kind == "prayer_unanswered")


def test_with_two_left_games_under_way_keep_waiting(board, game):
    assert Rules().prayer_at_once_for_two is False
    result, dice = offered(board, game)
    s = confess(board, only_two(result.state, rule=False), dice).state
    assert s.prayer.status == "praying"
    answered = resolve(board, s, dice).events[-1]
    assert "at_once" not in answered.data


def test_somebody_goes_out_during_the_prayer_and_two_are_left(board, game):
    result, dice = offered(board, game)
    result.state.rules.prayer_at_once_for_two = True
    s = confess(board, result.state, dice).state
    assert s.prayer.status == "praying"  # three of them: it waits
    result = act(board, s, dice, ActionType.RESIGN, "b")
    assert result.events[-1].kind == "prayer_answered" and result.events[-1].data["at_once"] is True
    assert result.state.prayer is None and result.state.current_player.id == "c"


def test_the_one_praying_goes_out(board, game):
    result, dice = offered(board, game)
    result.state.rules.prayer_at_once_for_two = True
    s = confess(board, result.state, dice).state
    result = act(board, s, dice, ActionType.RESIGN, "a")
    assert result.state.prayer is None and not any(e.kind.startswith("prayer") for e in result.events)


@pytest.mark.parametrize("heaven, kind", [(None, "prayer_answered"), (SilentHeaven, "prayer_unanswered")])
def test_at_the_boyberry_you_choose_who_to_pray_to(board, game, heaven, kind):
    """Only who answers changes: the same draw with the same odds, and every event says who it was."""
    there = board.model_copy(update={"voice": "boyberry"})
    for idol in IDOLS["boyberry"]:
        out, dice = offered(there, game, dice_cls=heaven)
        prayed = act(there, out.state, dice, ActionType.PRAY, answers=["good", "good", "bad"], idol=idol)
        assert prayed.state.prayer.idol == idol and prayed.events[0].data["idol"] == idol
        end = resolve(there, prayed.state, dice)
        assert next(e for e in end.events if e.kind == kind).data["idol"] == idol


def test_without_an_idol_nothing_says_so_and_only_the_ones_of_the_board_will_do(board, game):
    there = board.model_copy(update={"voice": "boyberry"})
    out, dice = offered(there, game)
    assert "idol" not in confess(there, out.state, dice).events[0].data  # an app from before choosing existed
    for where, idol in ((there, "nobody"), (board, "gaga")):
        with pytest.raises(InvalidAction, match="unknown_idol"):
            act(where, out.state, dice, ActionType.PRAY, answers=["good", "good", "bad"], idol=idol)
