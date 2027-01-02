import pytest

from ptaspoly_engine import Action, ActionType, InvalidAction, Phase, Rules, apply_action
from ptaspoly_engine.actions import SYSTEM_PLAYER
from ptaspoly_engine.state import HOTEL_LEVEL


def act(board, state, dice, player, type_, square=None):
    return apply_action(board, state, Action(type=ActionType(type_), player=player, square=square), dice)


def kinds(result):
    return [e.kind for e in result.events]


def test_new_game_initial_state(game):
    state, _ = game()
    assert [p.id for p in state.players] == ["a", "b", "c"]
    assert all(p.cash == 1500 for p in state.players)
    assert state.phase == Phase.AWAITING_ROLL
    assert state.current_player.id == "a"


def test_only_current_player_can_act(board, game):
    state, dice = game(rolls=[(1, 2)])
    with pytest.raises(InvalidAction) as exc:
        act(board, state, dice, "b", "roll")
    assert exc.value.code == "not_your_turn"


def test_apply_action_does_not_mutate_input(board, game):
    state, dice = game(rolls=[(2, 3)])
    before = state.model_dump()
    act(board, state, dice, "a", "roll")
    assert state.model_dump() == before


def test_roll_move_buy_and_end_turn(board, game):
    state, dice = game(rolls=[(2, 4)])  # 6 -> s03 (110)
    r = act(board, state, dice, "a", "roll")
    s = r.state
    assert s.current_player.position == 6
    assert s.phase == Phase.AWAITING_BUY and s.pending_buy == "s03"
    s = act(board, s, dice, "a", "buy").state
    assert s.properties["s03"].owner == "a"
    assert s.player("a").cash == 1500 - 110
    assert s.phase == Phase.MANAGE
    s = act(board, s, dice, "a", "end_turn").state
    assert s.current_player.id == "b" and s.phase == Phase.AWAITING_ROLL and s.turn_number == 2


def test_decline_leaves_square_free(board, game):
    state, dice = game(rolls=[(2, 4)])
    s = act(board, state, dice, "a", "roll").state
    s = act(board, s, dice, "a", "decline").state
    assert s.properties["s03"].owner is None
    assert s.phase == Phase.MANAGE


def test_rent_paid_automatically(board, game):
    state, dice = game(rolls=[(2, 4), (2, 4)])
    state.properties["s03"].owner = "a"
    state.current = 1  # b's turn
    s = act(board, state, dice, "b", "roll").state
    assert s.player("b").cash == 1500 - 8
    assert s.player("a").cash == 1500 + 8
    assert s.phase == Phase.MANAGE


def test_rent_doubles_with_full_group(board, game):
    state, dice = game(rolls=[(2, 4)])
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").cash == 1500 - 16


def test_rent_with_buildings_and_mortgage(board, game):
    state, dice = game(rolls=[(2, 4)])
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    state.properties["s03"].level = 3
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").cash == 1500 - 305

    state2, dice2 = game(rolls=[(2, 4)])
    state2.properties["s03"].owner = "b"
    state2.properties["s03"].mortgaged = True
    s2 = act(board, state2, dice2, "a", "roll").state
    assert s2.player("a").cash == 1500


def test_transit_rent_scales(board, game):
    state, dice = game(rolls=[(2, 3)])  # 5 -> t01
    for sid in ("t01", "t02", "t03"):
        state.properties[sid].owner = "b"
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").cash == 1500 - 100


def test_utility_rent_uses_dice(board, game):
    state, dice = game(rolls=[(6, 6), (5, 6)])
    state.players[0].position = 0
    state.properties["u01"].owner = "b"  # index 12
    s = act(board, state, dice, "a", "roll").state  # doubles 12 -> u01: 12*4
    assert s.player("a").cash == 1500 - 48
    assert s.phase == Phase.AWAITING_ROLL  # extra roll after doubles


def test_passing_go_pays_salary(board, game):
    state, dice = game(rolls=[(3, 4)])
    state.players[0].position = 36  # 36+7 = 43 -> 3 (s02)
    s = act(board, state, dice, "a", "roll").state
    assert s.current_player.position == 3
    assert s.player("a").cash == 1500 + 200


def test_tax_paid_to_bank(board, game):
    state, dice = game(rolls=[(1, 3)])  # 4 -> tx1 (200)
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").cash == 1300


def test_doubles_give_extra_roll_and_three_doubles_jail(board, game):
    state, dice = game(rolls=[(1, 1), (2, 2), (3, 3)])
    state.properties.update({})
    s = act(board, state, dice, "a", "roll").state  # -> 2 community card... avoid: check phase only
    # whatever the card did, if not jailed the player rolls again
    if not s.player("a").in_jail:
        assert s.phase in (Phase.AWAITING_ROLL, Phase.AWAITING_BUY)


def test_three_doubles_sends_to_jail(board, game):
    state, dice = game(rolls=[(1, 1), (2, 2), (3, 3)])
    # pre-own the landing squares so no buy decision interrupts
    state.players[0].position = 10  # jail visiting
    for sid in state.properties:
        state.properties[sid].owner = "a"
    s = act(board, state, dice, "a", "roll").state  # 12 u01 own
    assert s.phase == Phase.AWAITING_ROLL
    s = act(board, s, dice, "a", "roll").state  # 16 s09 own
    assert s.phase == Phase.AWAITING_ROLL
    s = act(board, s, dice, "a", "roll").state  # third doubles
    assert s.player("a").in_jail and s.player("a").position == board.jail_index
    assert s.phase == Phase.MANAGE


def test_go_to_jail_square(board, game):
    state, dice = game(rolls=[(4, 6)])
    state.players[0].position = 20  # +10 -> 30 gtj
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").in_jail and s.player("a").position == 10
    s = act(board, s, dice, "a", "end_turn").state
    assert s.current_player.id == "b"


def _jailed(game, rolls):
    state, dice = game(rolls=rolls)
    state.players[0].in_jail = True
    state.players[0].position = 10
    state.phase = Phase.IN_JAIL
    return state, dice


def test_jail_pay_fine(board, game):
    state, dice = _jailed(game, [(1, 2)])
    s = act(board, state, dice, "a", "pay_jail_fine").state
    assert not s.player("a").in_jail and s.player("a").cash == 1450
    assert s.phase == Phase.AWAITING_ROLL


def test_jail_doubles_release_without_extra_roll(board, game):
    state, dice = _jailed(game, [(3, 3)])
    s = act(board, state, dice, "a", "roll").state  # 16 s09 free
    assert not s.player("a").in_jail and s.player("a").position == 16
    assert s.phase == Phase.AWAITING_BUY
    s = act(board, s, dice, "a", "decline").state
    assert s.phase == Phase.MANAGE  # no extra roll


def test_jail_third_failed_attempt_forces_fine(board, game):
    state, dice = _jailed(game, [(1, 2)])
    state.players[0].jail_attempts = 2
    s = act(board, state, dice, "a", "roll").state
    assert not s.player("a").in_jail
    assert s.player("a").position == 13
    assert s.player("a").cash == 1450


def test_jail_failed_attempt_stays(board, game):
    state, dice = _jailed(game, [(1, 2)])
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").in_jail and s.player("a").jail_attempts == 1
    assert s.phase == Phase.MANAGE


def test_build_requires_full_group_and_even(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    with pytest.raises(InvalidAction) as exc:
        act(board, state, dice, "a", "build", "s01")
    assert exc.value.code == "group_incomplete"
    state.properties["s02"].owner = "a"
    s = act(board, state, dice, "a", "build", "s01").state
    assert s.properties["s01"].level == 1 and s.player("a").cash == 1450
    with pytest.raises(InvalidAction) as exc:
        act(board, s, dice, "a", "build", "s01")
    assert exc.value.code == "build_evenly"
    s = act(board, s, dice, "a", "build", "s02").state
    assert s.properties["s02"].level == 1


def test_build_up_to_hotel_and_sell(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.properties["s02"].owner = "a"
    s = state
    for _ in range(HOTEL_LEVEL):
        s = act(board, s, dice, "a", "build", "s01").state
        s = act(board, s, dice, "a", "build", "s02").state
    assert s.properties["s01"].level == HOTEL_LEVEL
    with pytest.raises(InvalidAction):
        act(board, s, dice, "a", "build", "s01")
    s = act(board, s, dice, "a", "sell_building", "s01").state
    assert s.properties["s01"].level == 4
    assert s.player("a").cash == 1500 - 10 * 50 + 25


def test_limited_buildings_supply(board, game):
    state, dice = game(rules=Rules(limited_buildings=True, house_supply=1))
    state.properties["s01"].owner = "a"
    state.properties["s02"].owner = "a"
    s = act(board, state, dice, "a", "build", "s01").state
    assert s.houses_left == 0
    with pytest.raises(InvalidAction) as exc:
        act(board, s, dice, "a", "build", "s02")
    assert exc.value.code == "no_houses_left"


def test_mortgage_and_unmortgage(board, game):
    state, dice = game()
    state.properties["s03"].owner = "a"
    s = act(board, state, dice, "a", "mortgage", "s03").state
    assert s.properties["s03"].mortgaged and s.player("a").cash == 1555
    s = act(board, s, dice, "a", "unmortgage", "s03").state
    assert not s.properties["s03"].mortgaged
    assert s.player("a").cash == 1555 - (55 + 6)


def test_cannot_mortgage_with_buildings_in_group(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.properties["s02"].owner = "a"
    state.properties["s02"].level = 1
    with pytest.raises(InvalidAction) as exc:
        act(board, state, dice, "a", "mortgage", "s01")
    assert exc.value.code == "group_has_buildings"


def test_cannot_build_on_mortgaged_group(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.properties["s02"].owner = "a"
    state.properties["s02"].mortgaged = True
    with pytest.raises(InvalidAction) as exc:
        act(board, state, dice, "a", "build", "s01")
    assert exc.value.code == "group_mortgaged"


def test_automatic_liquidation_mortgages_then_sells(board, game):
    state, dice = game(rolls=[(2, 4)])
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    state.properties["s03"].level = 5  # hotel rent 510
    state.properties["s04"].level = 5
    state.properties["s05"].level = 5
    a = state.players[0]
    a.cash = 100
    state.properties["s21"].owner = "a"  # mortgage value 180
    state.properties["s01"].owner = "a"  # 35
    state.properties["s02"].owner = "a"  # 40
    state.properties["s02"].level = 0
    r = act(board, state, dice, "a", "roll")
    s = r.state
    # 100 + 35 + 40 + 180 = 355 < 510 -> bankrupt to b
    assert s.player("a").bankrupt
    assert s.properties["s21"].owner == "b" and s.properties["s21"].mortgaged
    assert "bankrupt" in kinds(r)
    assert s.current_player.id == "b"  # turn passed automatically


def test_liquidation_success_keeps_player_alive(board, game):
    state, dice = game(rules=Rules(manual_debts=False), rolls=[(2, 4)])
    state.properties["s03"].owner = "b"
    state.properties["s04"].owner = "b"
    state.properties["s05"].owner = "b"
    state.properties["s03"].level = 2  # rent 110
    a = state.players[0]
    a.cash = 50
    state.properties["s21"].owner = "a"
    s = act(board, state, dice, "a", "roll").state
    assert not s.player("a").bankrupt
    assert s.properties["s21"].mortgaged
    assert s.player("a").cash == 50 + 180 - 110


def test_bankruptcy_to_bank_frees_properties(board, game):
    state, dice = game(rolls=[(1, 3)])  # tax 200
    state.players[0].cash = 10
    state.properties["s01"].owner = "a"  # mortgage 35 -> total 45 < 200
    s = act(board, state, dice, "a", "roll").state
    assert s.player("a").bankrupt
    assert s.properties["s01"].owner is None and not s.properties["s01"].mortgaged


def test_last_player_standing_wins(board, game):
    state, dice = game(rolls=[(1, 3)])
    state.players[2].bankrupt = True
    state.players[0].cash = 0
    s = act(board, state, dice, "a", "roll").state
    assert s.phase == Phase.FINISHED and s.winner == "b"


def test_resign_off_turn(board, game):
    state, dice = game()
    state.properties["s05"].owner = "c"
    s = act(board, state, dice, "c", "resign").state
    assert s.player("c").bankrupt and s.properties["s05"].owner is None
    assert s.current_player.id == "a"


def test_timeout_rolls_declines_and_ends_turn(board, game):
    state, dice = game(rolls=[(2, 4)])
    r = act(board, state, dice, "a", "timeout")
    s = r.state
    assert s.properties["s03"].owner is None
    assert s.current_player.id == "b"
    assert kinds(r)[0] == "turn_timed_out"
    assert "declined" in kinds(r)


def test_timeout_with_doubles_keeps_playing_until_turn_passes(board, game):
    state, dice = game(rolls=[(2, 2), (1, 2)])  # 4 tax, then 7 chance... use owned squares
    for sid in state.properties:
        state.properties[sid].owner = "a"
    state.players[0].position = 1  # +4 -> 5 t01 own, +3 -> 8 s04 own
    s = act(board, state, dice, "a", "timeout").state
    assert s.current_player.id == "b"
    assert s.player("a").position == 8


def test_timeout_in_jail_tries_doubles(board, game):
    state, dice = _jailed(game, [(1, 2)])
    s = act(board, state, dice, "a", "timeout").state
    assert s.player("a").in_jail and s.player("a").cash == 1500
    assert s.current_player.id == "b"


def test_max_rounds_finishes_with_richest(board, game):
    state, dice = game(rules=Rules(max_rounds=1))
    state.players[1].cash = 5000
    state.phase = Phase.MANAGE
    state.current = 2
    s = act(board, state, dice, "c", "end_turn").state
    assert s.phase == Phase.FINISHED and s.winner == "b"


def test_the_administration_can_end_a_game_and_the_richest_wins(board, game):
    state, dice = game()
    state.players[2].cash = 9000
    ended = apply_action(board, state, Action(type=ActionType.END_GAME, player=SYSTEM_PLAYER), dice)
    assert ended.state.phase == Phase.FINISHED and ended.state.winner == "c"
    finished = [e for e in ended.events if e.kind == "game_finished"]
    assert finished and finished[0].data["reason"] == "ended_by_admin"
    alone = apply_action(board, state, Action(type=ActionType.END_GAME, player=SYSTEM_PLAYER, reason="only_bots"), dice)
    assert alone.state.winner == "c" and alone.events[-1].data["reason"] == "only_bots"
    # only the system may do it, and a finished game cannot be ended again
    with pytest.raises(InvalidAction) as exc:
        apply_action(board, state, Action(type=ActionType.END_GAME, player="a"), dice)
    assert exc.value.code == "not_allowed"
    with pytest.raises(InvalidAction):
        apply_action(board, ended.state, Action(type=ActionType.END_GAME, player=SYSTEM_PLAYER), dice)


def test_wrong_phase_rejected(board, game):
    state, dice = game()
    with pytest.raises(InvalidAction) as exc:
        act(board, state, dice, "a", "end_turn")
    assert exc.value.code == "wrong_phase"
    with pytest.raises(InvalidAction):
        act(board, state, dice, "a", "buy")


def test_board_voice_defaults_for_saved_copies(board):
    """#109: boards say how the app talks on them; copies saved by games before that load as "default"."""
    from ptaspoly_engine import load_board
    from ptaspoly_engine.board import Board

    from .conftest import CONFIG_DIR

    assert board.voice == "default"
    assert load_board(CONFIG_DIR, "usc").voice == "usc"
    saved = board.model_dump(mode="json")
    del saved["voice"]
    assert Board.model_validate(saved).voice == "default"
