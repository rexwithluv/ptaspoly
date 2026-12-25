"""The numbers of one game (v3): what each player has done in it and, once it is over, how the money went.

Read from the events with `feats.fold`, like the achievements, every time they are asked for: nothing is kept,
and it works for games of any age. Only what the history of the game already tells everybody."""

from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ptaspoly_engine import Board

from ..models import Game, GameEvent
from .feats import Ev, fold, new_facts
from .games import game_board

# fact of `feats` → its name in the API
COUNTED = {
    "turns": "turns", "rent": "rent", "rent_paid": "rent_paid", "salary": "salary", "taxes": "taxes", "buys": "bought",
    "built": "built", "mortgages": "mortgages", "auctions": "auctions", "trades": "trades", "rolls": "rolls",
    "rolled_doubles": "doubles", "jailed": "jailed", "cards": "cards", "ruined": "ruined",
}
TOP = {"top_rent": "top_rent", "cash": "top_cash", "squares": "at_once"}


def _worth(board: Board, facts: dict[str, Any], pid: str) -> int:
    """What somebody had at that moment, counted like `net_worth` of the engine."""
    total = facts["seats"][pid]["cash"]
    for sid, (owner, level, mortgaged) in facts["sq"].items():
        if owner == pid:
            square = board.square(sid)
            total += square.mortgage_value if mortgaged else square.price or 0
            if level and square.group:
                total += level * board.group(square.group).build_cost
    return total


def game_stats(db: Session, game: Game) -> dict[str, Any]:
    board, seats = game_board(game), {p.engine_id: p for p in game.participants}
    over = game.status == "finished"
    rows = db.execute(
        select(GameEvent.kind, GameEvent.payload, GameEvent.auto, GameEvent.created_at)
        .where(GameEvent.game_id == game.id).order_by(GameEvent.seq)).all()
    events = [Ev(*row) for row in rows]
    facts, zones = new_facts(game.settings or {}), {p.engine_id: p.user.timezone for p in game.participants if p.user}

    visits: Counter[str] = Counter()
    rents: Counter[str] = Counter()
    for e in events:
        if e.kind == "moved":
            visits[board.squares[e.payload["to"]].id] += 1
        elif e.kind == "paid" and e.payload.get("reason") == "rent" and e.payload.get("square"):
            rents[e.payload["square"]] += int(e.payload["amount"])

    # round by round: what everybody had when each one ended, and nothing for who was already out
    worth: list[dict[str, Any]] = []

    def note(round_: int) -> None:
        worth.append({"round": round_, "worth": {
            seats[pid].id: _worth(board, facts, pid) for pid, s in facts["seats"].items() if pid in seats and not s["out"]}})

    start, now = 0, 0
    for i, e in enumerate(events):
        if e.kind == "turn_started" and int(e.payload.get("round") or 0) > now:
            fold(facts, game.board_snapshot, events[start:i], zones)
            start = i
            if over:
                note(now)
            now = int(e.payload["round"])
    fold(facts, game.board_snapshot, events[start:], zones)
    if over:
        note(now)

    def best(counter: Counter[str]) -> dict[str, Any] | None:
        found = min(counter.items(), key=lambda kv: (-kv[1], kv[0]), default=None)
        return {"square": found[0], "n": found[1]} if found else None

    return {
        "round": now, "finished": over,
        "players": [{
            "participant_id": seats[pid].id,
            **{name: s["n"].get(fact, 0) for fact, name in COUNTED.items()},
            **{name: s["top"].get(fact, 0) for fact, name in TOP.items()},
        } for pid, s in facts["seats"].items() if pid in seats],
        "sums": [sum(s["n"].get(f"sum:{n}", 0) for s in facts["seats"].values()) for n in range(2, 13)],
        "visited": best(visits), "earned": best(rents),
        "worth": worth,
    }
