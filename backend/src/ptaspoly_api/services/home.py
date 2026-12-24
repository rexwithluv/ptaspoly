"""The home screen (v3): your people in the square and "O Xornal", the news of your games and your friends.

Nobody writes anything here: every line comes from something that happened in a game. Of a game you
do not play you only learn what a friend did (won, went bankrupt...), never which game it was nor who
else was in it, and nothing at all if they hide their games (`profile_hidden`).
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from fastapi import status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer, selectinload

from ..models import Game, GameEvent, GameParticipant, NewsReaction, User
from .friends import are_friends, blocked_either_way_ids, friend_ids, person
from .games import address_of, display_name, error, player_colors

WINDOW = timedelta(days=3)
BIG_RENT = 400
NEWS = 6
PLAZA = 5
REACTIONS = ("viva", "jaja", "pesame")
STARTED = ("active", "finished")

# what makes the news in a game you play, and what of it is told about a friend who plays elsewhere
OUTSIDE = ("game_finished", "bankrupt", "built", "group_built", "paid")
KINDS = (*OUTSIDE, "resigned", "auction_won", "trade_executed")
# the everyday ones must not fill the paper
AT_MOST = {"auction_won": 1, "trade_executed": 2, "paid": 2}
# the front page goes to the biggest story, not to the latest
WEIGHT = {"game_finished": 5, "bankrupt": 4, "built": 3, "group_built": 3, "paid": 2}


def newsworthy(e: GameEvent) -> bool:
    p = e.payload
    if e.kind == "paid":
        return p.get("reason") == "rent" and bool(p.get("to")) and int(p.get("amount") or 0) >= BIG_RENT
    if e.kind in ("built", "group_built"):
        return int(p.get("level") or 0) >= 5  # a church, or what each board has instead
    return e.kind in KINDS and bool(p.get("player"))


def _star(e: GameEvent) -> str | None:
    """Whose news it is, as the engine names them: who collects a rent, not who pays it."""
    return e.payload.get("to") if e.kind == "paid" else e.payload.get("player")


def _other(e: GameEvent) -> str | None:
    return {"paid": e.payload.get("player"), "bankrupt": e.payload.get("creditor"),
            "trade_executed": e.payload.get("to")}.get(e.kind)


def home(db: Session, user: User, now: datetime) -> dict[str, Any]:
    friends = {u.id: u for u in db.scalars(select(User).where(
        User.id.in_(friend_ids(db, user.id)), User.disabled_at.is_(None)))}
    my_games = {gid: st for gid, st in db.execute(
        select(Game.id, Game.status).join(GameParticipant, GameParticipant.game_id == Game.id)
        .where(GameParticipant.user_id == user.id, Game.status.in_(STARTED)))}
    news = _news(db, user, friends, set(my_games), now)
    plaza = _plaza(db, user, friends, [gid for gid, st in my_games.items() if st == "active"], news)
    for n in news:
        for who in filter(None, (n["who"], n["other"])):
            del who["uid"]  # only to match the news with the people in the square
    return {"started": bool(my_games), "plaza": plaza, "news": news}


def _news(db: Session, user: User, friends: dict[int, User], mine: set[int], now: datetime) -> list[dict[str, Any]]:
    since = now - WINDOW
    recent = (GameEvent.kind.in_(KINDS), GameEvent.created_at >= since)
    latest = (GameEvent.created_at.desc(), GameEvent.id.desc())
    found = [e for e in db.scalars(
        select(GameEvent).where(GameEvent.game_id.in_(mine), *recent).order_by(*latest).limit(200)
    ) if newsworthy(e)] if mine else []
    open_friends = [uid for uid, u in friends.items() if "games" not in (u.profile_hidden or [])]
    if open_friends:
        seats: dict[int, set[str]] = {}
        for seat in db.scalars(select(GameParticipant).join(Game, Game.id == GameParticipant.game_id).where(
            GameParticipant.user_id.in_(open_friends), Game.status.in_(STARTED), GameParticipant.game_id.not_in(mine),
            or_(Game.finished_at.is_(None), Game.finished_at >= since),
        )):
            seats.setdefault(seat.game_id, set()).add(seat.engine_id)
        if seats:
            found += [e for e in db.scalars(
                select(GameEvent).where(GameEvent.game_id.in_(seats), GameEvent.kind.in_(OUTSIDE),
                                        GameEvent.created_at >= since).order_by(*latest).limit(200)
            ) if newsworthy(e) and _star(e) in seats[e.game_id]]
    found.sort(key=lambda e: (e.created_at, e.id), reverse=True)
    told: list[GameEvent] = []
    seen: Counter[str] = Counter()
    for e in found:
        if seen[e.kind] < AT_MOST.get(e.kind, NEWS):
            seen[e.kind] += 1
            told.append(e)
        if len(told) == NEWS:
            break
    if not told:
        return []
    lead = max(told, key=lambda e: (WEIGHT.get(e.kind, 1), e.created_at, e.id))
    told = [lead, *(e for e in told if e is not lead)]
    games = {g.id: g for g in db.scalars(
        select(Game).where(Game.id.in_({e.game_id for e in told})).options(
            defer(Game.state), defer(Game.settings),
            selectinload(Game.participants).selectinload(GameParticipant.user)))}
    reactions = reactions_of(db, user, [e.id for e in told])
    return [{**_item(e, games[e.game_id], user, e.game_id in mine, friends), "reactions": reactions[e.id]} for e in told]


def _item(e: GameEvent, game: Game, user: User, inside: bool, friends: dict[int, User]) -> dict[str, Any]:
    seats = {p.engine_id: p for p in game.participants}
    board = game.board_snapshot or {}
    squares = {s.get("id"): s.get("name") for s in board.get("squares", [])}

    def who(engine_id: str | None) -> dict[str, Any] | None:
        p = seats.get(engine_id or "")
        if p is None:
            return None
        return {
            "id": p.user_id if p.user_id in friends else None,  # only a friend has a page to open
            "uid": p.user_id,
            "me": p.user_id == user.id, "name": display_name(p, user.locale), "address": address_of(p),
            "piece": p.piece, "color": p.user.avatar_color if p.user else player_colors(game)[p.id],
        }

    d = e.payload
    where = d.get("square") or next(iter(d.get("squares") or []), None)
    return {
        "id": e.id,
        "kind": e.kind,
        "who": who(_star(e)),
        # who else was in it is only for who plays that game too
        "other": who(_other(e)) if inside else None,
        "game": {"id": game.public_id, "name": game.name} if inside else None,
        "voice": board.get("voice") or "default",
        "square": squares.get(where),
        "count": len(d.get("squares") or []) or 1,
        "amount": int(d.get("amount") or d.get("price") or 0),
        "at": e.created_at.isoformat(),
    }


def _plaza(db: Session, user: User, friends: dict[int, User], active: list[int], news: list[dict[str, Any]]) -> dict[str, Any]:
    """Who is in the square: first who waits for you, then who is playing, then who came by last.

    Friends, and whoever sits with you at a table that is still going (they already see each other).
    """
    people = dict(friends)
    waits: dict[int, dict[str, Any]] = {}
    shared: dict[int, dict[str, Any]] = {}
    if active:
        away = blocked_either_way_ids(db, user.id)
        for game in db.scalars(
            select(Game).where(Game.id.in_(active)).order_by(Game.turn_deadline.is_(None), Game.turn_deadline, Game.id)
            .options(defer(Game.state), defer(Game.settings), defer(Game.board_snapshot),
                     selectinload(Game.participants).selectinload(GameParticipant.user))
        ):
            me = next(p for p in game.participants if p.user_id == user.id)
            if me.status in ("bankrupt", "left"):
                continue
            my_turn = game.current_participant_id == me.id and not me.autopilot
            for p in game.participants:
                if (p.user is None or p.user_id in (user.id, *away) or p.user.disabled_at is not None
                        or p.status in ("bankrupt", "left")):
                    continue
                people.setdefault(p.user.id, p.user)
                shared.setdefault(p.user.id, {"id": game.public_id, "name": game.name})
                if my_turn:
                    waits.setdefault(p.user.id, {"id": game.public_id, "name": game.name})
    playing = set(shared) | (set(db.scalars(
        select(GameParticipant.user_id).join(Game, Game.id == GameParticipant.game_id)
        .where(Game.status == "active", GameParticipant.user_id.in_(friends),
               GameParticipant.status.not_in(("bankrupt", "left"))))) if friends else set())
    never = datetime(1970, 1, 1)
    # a page hidden from friends does not say either that they are playing somewhere
    order = sorted(people.values(), key=lambda u: (
        0 if u.id in waits else 1 if u.id in playing and (u.id in shared or "games" not in (u.profile_hidden or [])) else 2,
        -((u.last_seen_at or never) - never).total_seconds(), u.id))
    says: dict[int, str] = {}
    for n in sorted(news, key=lambda n: n["at"], reverse=True):
        if n["who"] and n["who"]["uid"] is not None:
            says.setdefault(n["who"]["uid"], n["kind"])
    return {
        "people": [{**{k: v for k, v in person(u).items() if k not in ("username", "pronouns")},
                    "friend": u.id in friends, "waits": waits.get(u.id), "shared": shared.get(u.id), "says": says.get(u.id)}
                   for u in order[:PLAZA]],
        "more": max(0, len(order) - PLAZA),
    }


# ------------------------------------------------------------------ reactions

def reactions_of(db: Session, user: User, event_ids: list[int]) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {i: {**dict.fromkeys(REACTIONS, 0), "mine": None} for i in event_ids}
    for event_id, kind, n in db.execute(
        select(NewsReaction.event_id, NewsReaction.kind, func.count())
        .where(NewsReaction.event_id.in_(event_ids)).group_by(NewsReaction.event_id, NewsReaction.kind)
    ):
        out[event_id][kind] = n
    for event_id, kind in db.execute(select(NewsReaction.event_id, NewsReaction.kind).where(
            NewsReaction.event_id.in_(event_ids), NewsReaction.user_id == user.id)):
        out[event_id]["mine"] = kind
    return out


def _news_for(db: Session, user: User, event_id: int) -> GameEvent:
    """A piece of news this person can read and that is not about them; anything else does not exist."""
    e = db.get(GameEvent, event_id)
    if e is not None and newsworthy(e):
        seats = {p.engine_id: p for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id == e.game_id))}
        star = seats.get(_star(e) or "")
        if star is not None and star.user_id != user.id:
            if any(p.user_id == user.id for p in seats.values()):
                return e
            if star.user_id is not None and e.kind in OUTSIDE and are_friends(db, user.id, star.user_id):
                owner = db.get(User, star.user_id)
                if owner and owner.disabled_at is None and "games" not in (owner.profile_hidden or []):
                    return e
    raise error("news_not_found", status.HTTP_404_NOT_FOUND)


def react(db: Session, user: User, event_id: int, kind: str | None) -> dict[str, Any]:
    """One reaction for each person and piece of news: another one replaces it, None takes it off."""
    e = _news_for(db, user, event_id)
    mine = select(NewsReaction).where(NewsReaction.event_id == e.id, NewsReaction.user_id == user.id)
    if kind is None:
        db.execute(delete(NewsReaction).where(NewsReaction.event_id == e.id, NewsReaction.user_id == user.id))
    elif row := db.scalar(mine):
        row.kind = kind
    else:
        try:
            with db.begin_nested():
                db.add(NewsReaction(event_id=e.id, user_id=user.id, kind=kind))
        except IntegrityError:  # two taps at once: the other one got there first
            if row := db.scalar(mine):
                row.kind = kind
    db.flush()
    return reactions_of(db, user, [e.id])[e.id]


def forget(db: Session, user: User) -> None:
    db.execute(delete(NewsReaction).where(NewsReaction.user_id == user.id))


def export(db: Session, user: User) -> list[dict[str, Any]]:
    return [{"news": r.event_id, "reaction": r.kind, "at": r.created_at.isoformat()}
            for r in db.scalars(select(NewsReaction).where(NewsReaction.user_id == user.id).order_by(NewsReaction.id))]
