"""A player's own numbers, told in sentences on the profile and (later) the home screen (#78, #79)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Game, GameEvent, GameParticipant, User


def player_stats(db: Session, user: User, now: datetime) -> dict[str, Any]:
    seats = db.execute(
        select(GameParticipant, Game).join(Game, Game.id == GameParticipant.game_id)
        .where(GameParticipant.user_id == user.id, Game.status.in_(("active", "finished")))
    ).all()
    finished = [(p, g) for p, g in seats if g.status == "finished"]
    data: dict[str, Any] = {
        "games": {
            "played": len(seats),
            "active": len(seats) - len(finished),
            "finished": len(finished),
            "won": sum(1 for p, g in finished if g.winner_participant_id == p.id),
        },
        "rent": {"total": 0, "week": 0},
        "best_square": None,
        "on_time_streak": 0,
    }
    if not seats:
        return data

    me_in = {g.id: p for p, g in seats}
    games = {g.id: g for _, g in seats}
    week_ago = now - timedelta(days=7)
    by_square: Counter[tuple[int, str]] = Counter()
    rent_rows = db.execute(
        select(GameEvent.game_id, GameEvent.payload, GameEvent.created_at)
        .where(GameEvent.game_id.in_(me_in), GameEvent.kind == "paid")
    )
    for game_id, payload, created_at in rent_rows:
        if payload.get("reason") != "rent" or payload.get("to") != me_in[game_id].engine_id:
            continue
        amount = int(payload.get("amount") or 0)
        data["rent"]["total"] += amount
        if created_at >= week_ago:
            data["rent"]["week"] += amount
        if payload.get("square"):
            by_square[(game_id, payload["square"])] += amount
    if by_square:
        (game_id, square_id), amount = by_square.most_common(1)[0]
        square = next((s for s in games[game_id].board_snapshot.get("squares", []) if s.get("id") == square_id), None)
        if square:
            data["best_square"] = {"name": square.get("name"), "amount": amount}

    # turns played in time since the last one that ran out (the turn being played now does not count yet)
    mine = {p.id: g for p, g in seats}
    turns = db.execute(
        select(GameEvent.kind, GameEvent.participant_id, GameEvent.turn_number)
        .where(GameEvent.participant_id.in_(mine), GameEvent.kind.in_(("turn_started", "turn_timed_out")))
        .order_by(GameEvent.created_at.desc(), GameEvent.id.desc())
        .limit(500)
    )
    for kind, participant_id, turn_number in turns:
        if kind == "turn_timed_out":
            break
        g = mine[participant_id]
        if g.status == "active" and g.current_participant_id == participant_id and g.turn_number == turn_number:
            continue
        data["on_time_streak"] += 1
    return data
