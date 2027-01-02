"""Profiles (v3): the page your friends can visit, and your own.

Only friends see each other's: for anyone else there is no profile, with the same answer as for
someone who does not exist. Its owner can hide parts of it (`HIDEABLE`), and the name of a game is
only told to who played it.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, defer

from ..models import COUNTS, Friendship, Game, GameEvent, GameParticipant, User
from . import achievements
from .friends import person
from .stats import player_stats

COVERS = ("vila", "ria", "noite", "campus")  # everyone has these; others are won (services/achievements.py)
HIDEABLE = ("numbers", "games", "medals")
RECENT = 3
STARTED = ("active", "finished")


def profile(db: Session, user: User, viewer: User, now: datetime, friendship: Friendship | None = None) -> dict[str, Any]:
    mine = user.id == viewer.id
    hidden = [k for k in HIDEABLE if k in (user.profile_hidden or [])]
    return {
        "person": {**person(user), "motto": user.motto, "cover": user.cover,
                   "frame": user.frame, "title": user.title, "house": user.house and not user.house_hidden,
                   "since": user.created_at.date().isoformat()},
        "mine": mine,
        "friendship_id": friendship.id if friendship else None,
        # a friend is not told that there is something hidden: it is just not there
        "hidden": hidden if mine else [],
        "numbers": player_stats(db, user, now) if mine or "numbers" not in hidden else None,
        "recent": recent_games(db, user, viewer) if mine or "games" not in hidden else None,
        "medals": achievements.medals(db, user, viewer) if mine or "medals" not in hidden else None,
        "almost": achievements.almost(db, user) if mine else None,
        "versus": None if mine else versus(db, viewer, user),
    }


def recent_games(db: Session, user: User, viewer: User) -> list[dict[str, Any]]:
    """The last finished games and how they went, newest first."""
    rows = db.execute(
        select(GameParticipant, Game).join(Game, Game.id == GameParticipant.game_id)
        .where(GameParticipant.user_id == user.id, Game.status == "finished", COUNTS, Game.finished_at.is_not(None))
        .options(defer(Game.state), defer(Game.settings))
        .order_by(Game.finished_at.desc(), Game.id.desc()).limit(RECENT)
    ).all()
    if not rows:
        return []
    ids = [g.id for _, g in rows]
    seats = {gid: n for gid, n in db.execute(
        select(GameParticipant.game_id, func.count()).where(GameParticipant.game_id.in_(ids))
        .group_by(GameParticipant.game_id))}
    also_there = set(ids) if user.id == viewer.id else set(db.scalars(
        select(GameParticipant.game_id).where(GameParticipant.game_id.in_(ids), GameParticipant.user_id == viewer.id)))
    worth: dict[int, dict[str, int]] = {gid: payload.get("net_worth") or {} for gid, payload in db.execute(
        select(GameEvent.game_id, GameEvent.payload)
        .where(GameEvent.game_id.in_(ids), GameEvent.kind == "game_finished"))}
    out = []
    for seat, game in rows:
        there = game.id in also_there
        out.append({
            "id": game.public_id if there else None,
            "name": game.name if there else None,
            "board": (game.board_snapshot or {}).get("name"),
            "finished_at": game.finished_at.isoformat() if game.finished_at else None,
            "players": seats[game.id],
            **_result(seat, game, worth.get(game.id, {})),
        })
    return out


def _result(seat: GameParticipant, game: Game, worth: dict[str, int]) -> dict[str, Any]:
    if game.winner_participant_id == seat.id:
        return {"result": "won", "place": 1}
    if seat.engine_id not in worth:  # out before the end: ruined or gone
        return {"result": "bankrupt" if seat.status == "bankrupt" else "left", "place": None}
    # the winner first, whatever they had (someone may win because the others gave up)
    above = sum(1 for k, v in worth.items() if k != seat.engine_id and v > worth[seat.engine_id])
    return {"result": "played", "place": max(2, above + 1)}


def versus(db: Session, me: User, other: User) -> dict[str, Any] | None:
    """You and a friend, over every game you both sat in; None if there is none yet."""
    seats: dict[int, dict[int, GameParticipant]] = {}
    for seat in db.scalars(
        select(GameParticipant).join(Game, Game.id == GameParticipant.game_id)
        .where(GameParticipant.user_id.in_((me.id, other.id)), Game.status.in_(STARTED))
    ):
        seats.setdefault(seat.game_id, {})[seat.user_id or 0] = seat
    both = {gid: pair for gid, pair in seats.items() if len(pair) == 2}
    if not both:
        return None
    totals = {uid: {"won": 0, "rent": 0, "auctions": 0, "ruined": 0} for uid in (me.id, other.id)}
    finished = 0
    for gid, status, winner in db.execute(
        select(Game.id, Game.status, Game.winner_participant_id).where(Game.id.in_(both))
    ):
        if status == "finished":
            finished += 1
            for uid, seat in both[gid].items():
                totals[uid]["won"] += int(winner == seat.id)
    for gid, kind, participant_id, payload in db.execute(
        select(GameEvent.game_id, GameEvent.kind, GameEvent.participant_id, GameEvent.payload)
        .where(GameEvent.game_id.in_(both), GameEvent.kind.in_(("paid", "auction_won", "bankrupt")),
               GameEvent.participant_id.in_([seat.id for pair in both.values() for seat in pair.values()]))
    ):
        for uid, rival in ((me.id, other.id), (other.id, me.id)):
            seat, their = both[gid][uid], both[gid][rival]
            if kind == "auction_won":
                totals[uid]["auctions"] += int(participant_id == seat.id)
            elif participant_id != their.id:
                continue
            elif kind == "paid" and payload.get("reason") == "rent" and payload.get("to") == seat.engine_id:
                totals[uid]["rent"] += int(payload.get("amount") or 0)
            elif kind == "bankrupt" and payload.get("creditor") == seat.engine_id:
                totals[uid]["ruined"] += 1
    return {"games": len(both), "finished": finished, "you": totals[me.id], "them": totals[other.id]}
