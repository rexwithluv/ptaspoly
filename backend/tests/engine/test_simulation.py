"""Random bots play many full games; the engine must never crash or break invariants."""

import os
import random

import pytest

from ptaspoly_engine import (
    Action,
    ActionType,
    InvalidAction,
    Rules,
    SeededDice,
    allowed_actions,
    apply_action,
    invariants,
    list_boards,
    load_board,
    new_game,
)
from ptaspoly_engine.state import Phase

from .conftest import CONFIG_DIR

# number of random games; CI lowers it on pull requests (PTASPOLY_SIM_SEEDS)
SEEDS = int(os.environ.get("PTASPOLY_SIM_SEEDS", "120"))


def check_invariants(board, state):
    assert not invariants.check_invariants(board, state)


@pytest.mark.parametrize("seed", range(SEEDS))
def test_random_games_terminate(board, seed):
    rng = random.Random(seed)
    dice = SeededDice(seed)
    rules = Rules(max_rounds=60, limited_buildings=seed % 2 == 0)
    players = [f"p{i}" for i in range(rng.randint(2, 6))]
    state = new_game(board, players, rules, dice).state
    for _ in range(5000):
        if state.finished:
            break
        pid = state.current_player.id
        options = allowed_actions(board, state, pid)
        options = [o for o in options if o not in ("resign", "build_group")] or ["resign"]
        choice = rng.choice(options)
        group = choice == "build" and rng.random() < 0.5  # the whole group: another way to build
        if rng.random() < 0.05:
            choice = "timeout"
        square = None
        if choice in ("build", "sell_building", "mortgage", "unmortgage"):
            owned = state.owned_by(pid)
            if not owned:
                continue
            square = rng.choice(owned)
        try:
            state = apply_action(
                board, state, Action(type=ActionType("build_group" if group and square else choice), player=pid, square=square), dice
            ).state
        except InvalidAction:
            continue
        check_invariants(board, state)
    assert state.finished, "game did not finish within the round limit"
    assert state.phase == Phase.FINISHED


@pytest.mark.parametrize("board_id", list_boards(CONFIG_DIR))
@pytest.mark.parametrize("seed", range(4))
def test_every_board_plays_to_the_end(board_id, seed):
    """Every board in config/ loads, its cards point at real squares and games finish."""
    board = load_board(CONFIG_DIR, board_id)
    rng, dice = random.Random(seed), SeededDice(seed)
    state = new_game(board, ["a", "b", "c"], Rules(max_rounds=40), dice).state
    for _ in range(4000):
        if state.finished:
            break
        pid = state.current_player.id
        options = [o for o in allowed_actions(board, state, pid) if o not in ("resign", "build_group")] or ["resign"]
        choice = rng.choice(options)
        group = choice == "build" and rng.random() < 0.5  # the whole group: another way to build
        square = rng.choice(state.owned_by(pid) or [None]) if choice in ("build", "sell_building", "mortgage", "unmortgage") else None
        if choice in ("build", "sell_building", "mortgage", "unmortgage") and square is None:
            continue
        try:
            state = apply_action(board, state, Action(type=ActionType("build_group" if group and square else choice), player=pid, square=square), dice).state
        except InvalidAction:
            continue
        check_invariants(board, state)
    assert state.finished
