"""«Que lo haga el banco» shows what the bank would do before you press it: the preview has to be
exactly what happens when you do."""

from pathlib import Path

from ptaspoly_api.services.games import liquidation_preview
from ptaspoly_engine import Action, ActionType, FixedDice, Rules, apply_action, load_board, new_game

CONFIG = Path(__file__).resolve().parents[2] / "config"


def _in_debt():
    board = load_board(CONFIG, "default")
    dice = FixedDice([(2, 4)])
    state = new_game(board, ["a", "b", "c"], Rules(), dice).state
    for sid in ("s03", "s04", "s05"):
        state.properties[sid].owner = "b"
    state.properties["s03"].level = 3  # rent 305
    state.players[0].cash = 100
    state.properties["s21"].owner = "a"  # mortgage value 180
    state.properties["s09"].owner = "a"  # 95
    state.properties["s10"].owner = "a"  # 95: not needed, must stay untouched
    state = apply_action(board, state, Action(type=ActionType.ROLL, player="a"), dice).state
    assert state.debt is not None and state.debt.amount == 305
    return board, state


def test_preview_is_what_the_bank_then_does():
    board, state = _in_debt()
    before = state.model_copy(deep=True)
    preview = liquidation_preview(board, state, "a")
    assert state == before, "the preview must not touch the game"
    assert preview["debt"] == 305 and preview["creditor"] == "b" and preview["cash"] == 100
    # cheapest first: s09 (95) is not enough with 100, then s10 (95) still not, then s21 (180)
    assert [(s["kind"], s["square"], s["amount"]) for s in preview["steps"]] == [
        ("mortgage", "s09", 95), ("mortgage", "s10", 95), ("mortgage", "s21", 180)]
    assert preview["raised"] == 370 and not preview["bankrupt"] and preview["short"] == 0
    assert preview["left"] == 100 + 370 - 305
    # getting them back: mortgage value + 10 %, rounded up
    assert preview["unmortgage_cost"] == (95 + 10) + (95 + 10) + (180 + 18)

    done = apply_action(board, state, Action(type=ActionType.AUTO_LIQUIDATE, player="a"), FixedDice([])).state
    assert done.player("a").cash == preview["left"]
    assert {sid for sid in ("s09", "s10", "s21") if done.properties[sid].mortgaged} == set(preview["mortgaged"])


def test_only_for_whoever_owes_money():
    board, state = _in_debt()
    assert liquidation_preview(board, state, "b") is None
    calm = new_game(board, ["a", "b"], Rules(), FixedDice([])).state
    assert liquidation_preview(board, calm, "a") is None
