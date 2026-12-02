"""Save game states produced by the engine of a given release, for the compatibility tests.

Run it with the release you want to capture on the import path, e.g. for the code at tag/commit X:

    git worktree add /tmp/old X
    PYTHONPATH=/tmp/old/backend/src python -P backend/tests/compat/make_fixtures.py \\
        --config /tmp/old/config --label phase2 --out backend/tests/compat/saved

It only uses engine functions that every release has (new_game, apply_action,
allowed_actions, load_board), so it keeps working with old versions.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from ptaspoly_engine import (
    Action,
    ActionType,
    InvalidAction,
    Rules,
    SeededDice,
    allowed_actions,
    apply_action,
    load_board,
    new_game,
)

MANAGEMENT = {"build", "sell_building", "mortgage", "unmortgage"}


def play(board, seed: int, players: int, rules: Rules, snapshots: int):
    rng = random.Random(seed)
    dice = SeededDice(seed)
    state = new_game(board, [f"p{i}" for i in range(players)], rules, dice).state
    taken, seen_phases = [], set()
    for step in range(4000):
        if state.finished or len(taken) >= snapshots:
            break
        phase = str(state.phase.value)
        if phase not in seen_phases or (step and step % 150 == 0):
            seen_phases.add(phase)
            taken.append((step, state.model_dump(mode="json")))
        pid = state.current_player.id
        options = [o for o in allowed_actions(board, state, pid) if o != "resign"] or ["resign"]
        # favour buying and building so saved games have owners, houses and mortgages
        weights = [4 if o in ("buy", "build") else 1 for o in options]
        choice = rng.choices(options, weights)[0]
        square = None
        if choice in MANAGEMENT:
            owned = [s for s, p in state.properties.items() if p.owner == pid]
            if not owned:
                continue
            square = rng.choice(owned)
        try:
            state = apply_action(board, state, Action(type=ActionType(choice), player=pid, square=square), dice).state
        except InvalidAction:
            continue
    taken.append(("end", state.model_dump(mode="json")))
    return taken


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--board", default="default")
    args = ap.parse_args()
    board = load_board(args.config, args.board)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    games = [
        (1, 3, Rules()),
        (2, 6, Rules(limited_buildings=True)),
        (3, 2, Rules(max_rounds=80, starting_cash=800)),
    ]
    board_file = f"{args.label}-{args.board}.board.json"
    (out / board_file).write_text(json.dumps(board.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":")))
    n = 0
    for seed, players, rules in games:
        for step, state in play(board, seed, players, rules, snapshots=6):
            name = f"{args.label}-{args.board}-seed{seed}-{step}.json"
            doc = {"release": args.label, "board": board_file, "state": state}
            (out / name).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
            n += 1
    print(f"saved {n} states to {out}")


if __name__ == "__main__":
    main()
