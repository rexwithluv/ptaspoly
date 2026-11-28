"""Random bots play many full games; the engine must never crash or break invariants."""

import os
import random

import pytest

from casina_engine import (
    Action,
    ActionType,
    InvalidAction,
    Rules,
    SeededDice,
    allowed_actions,
    apply_action,
    invariants,
    new_game,
)
from casina_engine.state import Phase

# number of random games; CI lowers it on pull requests (CASINA_SIM_SEEDS)
SEEDS = int(os.environ.get("CASINA_SIM_SEEDS", "120"))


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
        options = [o for o in options if o != "resign"] or ["resign"]
        choice = rng.choice(options)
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
                board, state, Action(type=ActionType(choice), player=pid, square=square), dice
            ).state
        except InvalidAction:
            continue
        check_invariants(board, state)
    assert state.finished, "game did not finish within the round limit"
    assert state.phase == Phase.FINISHED
