"""Games saved by earlier releases must keep loading and playing with this one.

``saved/`` holds states produced by the engine of each past release (see make_fixtures.py).
When a release changes the state format or the rules, add its own fixtures and keep the old
ones: deleting a fixture to make a test pass means that release would break running games.
"""

import json
import random
from pathlib import Path

import pytest

from ptaspoly_engine import (
    SYSTEM_PLAYER,
    Action,
    ActionType,
    Bid,
    Board,
    GameState,
    InvalidAction,
    Rules,
    SeededDice,
    allowed_actions,
    apply_action,
    check_invariants,
)

SAVED = Path(__file__).parent / "saved"
STATES = sorted(p for p in SAVED.glob("*.json") if not p.name.endswith(".board.json"))
MANAGEMENT = {"build", "sell_building", "mortgage", "unmortgage"}


def load(path: Path) -> tuple[Board, GameState, dict]:
    doc = json.loads(path.read_text())
    board = Board.model_validate(json.loads((SAVED / doc["board"]).read_text()))
    return board, GameState.model_validate(doc["state"]), doc["state"]


def test_there_are_saved_games_from_every_release():
    releases = {json.loads(p.read_text())["release"] for p in STATES}
    assert {"mvp", "phase2"} <= releases


@pytest.mark.parametrize("path", STATES, ids=lambda p: p.stem)
def test_saved_game_loads_and_keeps_playing(path):
    board, state, raw = load(path)
    assert check_invariants(board, state) == []
    # loading never changes what was saved (money, owners, positions, turn)
    dumped = state.model_dump(mode="json")
    for key in ("players", "properties", "current", "phase", "turn_number", "round"):
        assert dumped[key] == raw[key], key
    for field, value in raw["rules"].items():
        assert dumped["rules"][field] == value, f"rules.{field} changed on load"

    seed = sum(map(ord, path.stem))
    rng, dice = random.Random(seed), SeededDice(seed)
    for _ in range(300):
        if state.finished:
            break
        if state.auctions and rng.random() < 0.2:  # the worker closes sealed auctions
            key = next(iter(state.auctions))
            bidders = [p.id for p in state.active_players()]
            bids = [Bid(player=rng.choice(bidders), amount=state.auctions[key].min_bid)]
            action = Action(type=ActionType.RESOLVE_AUCTION, player=SYSTEM_PLAYER, auction=key, bids=bids)
        else:
            pid = state.current_player.id
            options = [o for o in allowed_actions(board, state, pid) if o not in ("resign", "build_group")] or ["resign"]
            choice = rng.choice(options)
            group = choice == "build" and rng.random() < 0.5  # the whole group: another way to build
            square = None
            if choice in MANAGEMENT:
                owned = state.owned_by(pid)
                if not owned:
                    continue
                square = rng.choice(owned)
            action = Action(type=ActionType("build_group" if group and square else choice), player=pid, square=square)
        try:
            state = apply_action(board, state, action, dice).state
        except InvalidAction:
            continue
        assert check_invariants(board, state) == [], action


def test_rule_defaults_never_change():
    """A default is what a saved game that predates its field plays with.

    Changing one would silently change running games. To add a rule, add a field whose
    default keeps the old behaviour, add it to rules_defaults.json, and give new games the
    new behaviour explicitly (bumping RULES_VERSION).
    """
    frozen = json.loads((Path(__file__).parent / "rules_defaults.json").read_text())
    current = Rules().model_dump(mode="json")
    assert set(current) >= set(frozen), "a rule was removed: saved games still have it"
    for field, value in frozen.items():
        assert current[field] == value, f"default of rules.{field} changed"
    new = set(current) - set(frozen)
    assert not new, f"add {sorted(new)} to rules_defaults.json with a default that keeps old games as they were"
