"""A player's own numbers, told in sentences on the profile and (later) the home screen (#78, #79)."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, defer, selectinload, undefer

from ..models import Game, GameEvent, GameParticipant, User
from .games import address_of, display_name, serialize_event


def _seats(db: Session, user: User) -> list[tuple[GameParticipant, Game]]:
    """The user's running and finished games. Without their big columns (state, board): almost every
    game is only counted here, and the one or two that need their board ask for it."""
    return [(p, g) for p, g in db.execute(
        select(GameParticipant, Game).join(Game, Game.id == GameParticipant.game_id)
        .where(GameParticipant.user_id == user.id, Game.status.in_(("active", "finished")))
        .options(defer(Game.state), defer(Game.board_snapshot), defer(Game.settings))
    )]


def player_stats(
    db: Session, user: User, now: datetime, seats: list[tuple[GameParticipant, Game]] | None = None,
) -> dict[str, Any]:
    seats = _seats(db, user) if seats is None else seats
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
        "top_rent": 0,  # the most collected at once
        "bankruptcies": sum(1 for p, _ in seats if p.status == "bankrupt"),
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
        data["top_rent"] = max(data["top_rent"], amount)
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
        # the games too, not just the seats: that is what the index on game_id, kind and created_at needs
        .where(GameEvent.game_id.in_(me_in), GameEvent.participant_id.in_(mine),
               GameEvent.kind.in_(("turn_started", "turn_timed_out")))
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


# what makes the news on the home screen and in "O Xornal" (#78)
HOME_KINDS = ("auction_won", "trade_executed", "bankrupt", "resigned", "game_finished", "built", "group_built", "paid")
BIG_RENT = 200


def local_today(user: User, now: datetime) -> date:
    """Today's date where the player lives (`now` is naive UTC)."""
    try:
        zone = ZoneInfo(user.timezone or "Europe/Madrid")
    except Exception:  # noqa: BLE001 - a bad stored zone must not break the home screen
        zone = ZoneInfo("Europe/Madrid")
    return now.replace(tzinfo=ZoneInfo("UTC")).astimezone(zone).date()


def _newsworthy(e: GameEvent) -> bool:
    p = e.payload
    if e.kind == "paid":
        return p.get("reason") == "rent" and int(p.get("amount") or 0) >= BIG_RENT
    if e.kind in ("built", "group_built"):
        return int(p.get("level") or 0) >= 5  # a "piso universitario"
    return True


def home_feed(db: Session, user: User, now: datetime, limit: int = 8) -> dict[str, Any]:
    """Stats, the last day's highlights of your games and whether today's paper is still unread."""
    seats = _seats(db, user)
    games = {g.id: g for _, g in seats}
    highlights: list[dict[str, Any]] = []
    if games:
        rows = db.scalars(
            select(GameEvent).where(
                GameEvent.game_id.in_(games), GameEvent.kind.in_(HOME_KINDS),
                GameEvent.created_at >= now - timedelta(hours=24),
            ).order_by(GameEvent.created_at.desc(), GameEvent.id.desc()).limit(limit * 6)
        )
        for e in rows:
            if _newsworthy(e):
                highlights.append({"game": games[e.game_id].public_id, **serialize_event(e)})
            if len(highlights) == limit:
                break
    used = {h["game"] for h in highlights}
    told = db.scalars(
        select(Game).where(Game.id.in_([g.id for g in games.values() if g.public_id in used]))
        .options(undefer(Game.board_snapshot), selectinload(Game.participants).selectinload(GameParticipant.user))
    ).all() if used else []
    return {
        "stats": player_stats(db, user, now, seats),
        "highlights": highlights,
        # just what the frontend needs to tell each highlight in words
        "games": {
            g.public_id: {
                "name": g.name,
                "board": {"squares": [{"id": s.get("id"), "name": s.get("name")}
                                      for s in (g.board_snapshot or {}).get("squares", [])]},
                "participants": [{"engine_id": p.engine_id, "name": display_name(p, user.locale),
                                  "address": address_of(p)} for p in g.participants],
                "me": next((p.engine_id for p in g.participants if p.user_id == user.id), None),
            }
            for g in told
        },
        "paper": user.last_paper_date != local_today(user, now),
    }
