"""A running game on hold: nothing moves in it until one of its players comes back.

The administration pauses it, usually because the bank was playing for everybody. The dates of the
game stay as they were and the worker leaves it alone (``running``, ``of_running``); when somebody
comes back, every date moves forward by what the pause lasted, so nothing runs out because of it.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import Game, GameEvent, GameParticipant, User
from ..notifications.dispatcher import enqueue
from .games import _note_payload, bump_activity, display_name, error, participant_of, set_autopilot


def _people(game: Game) -> list[GameParticipant]:
    return [p for p in game.participants if p.user_id and p.status in ("active", "dormant")]


def _say(db: Session, game: Game, kind: str, who: GameParticipant | None) -> None:
    last_seq = db.scalar(select(func.max(GameEvent.seq)).where(GameEvent.game_id == game.id)) or 0
    db.add(GameEvent(
        game_id=game.id, seq=last_seq + 1, turn_number=game.turn_number, participant_id=who.id if who else None,
        kind=kind, payload={"player": who.engine_id if who else None}, auto=who is None, created_at=utcnow(),
    ))
    bump_activity(db, game)


def pause(db: Session, game: Game) -> None:
    """The caller holds the row lock. Everybody still in is told, also who is on autopilot: it is them
    the game waits for."""
    if game.status != "active" or game.practice:
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    if game.paused_at is not None:
        return
    game.paused_at = utcnow()
    _say(db, game, "game_paused", None)
    for p in _people(game):
        enqueue(db, p.user_id, "game_paused", _note_payload(game),
                f"game_paused:{game.id}:{p.user_id}:{game.paused_at.isoformat()}", game.id)


def move_dates(game: Game, now: datetime) -> None:
    """Take the game off hold: every date of it goes forward by what the pause lasted."""
    assert game.paused_at is not None
    gone = now - game.paused_at
    for field in ("turn_started_at", "turn_deadline", "reminder_at", "prayer_until"):
        if (at := getattr(game, field)) is not None:
            setattr(game, field, at + gone)
    prayer = (game.state or {}).get("prayer")
    if prayer and game.prayer_until is not None:  # the copy the page counts down with
        game.state = {**game.state, "prayer": {**prayer, "until": game.prayer_until.isoformat() + "Z"}}
    for auction in game.auctions:
        if auction.status == "open":
            auction.ends_at += gone
    for offer in game.trade_offers:
        if offer.status == "pending":
            offer.expires_at += gone
    for p in game.participants:
        if p.autopilot_since is not None:
            p.autopilot_since += gone  # the bank was not playing for them meanwhile
    game.paused_at = None


def resume(db: Session, game: Game, user: User | None = None) -> None:
    """``user`` comes back and plays their own turns from now on; without one, it is the administration.
    The caller holds the row lock."""
    me = None
    if user is not None:
        me = participant_of(game, user)
        if me is None:
            raise error("not_in_game", status.HTTP_403_FORBIDDEN)
        if me not in _people(game):
            raise error("player_out", status.HTTP_403_FORBIDDEN)
    if game.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    if game.paused_at is None:
        return
    since = game.paused_at
    move_dates(game, utcnow())
    if user is not None:
        set_autopilot(db, game, user, False)
    db.flush()
    _say(db, game, "game_resumed", me)
    for p in _people(game):
        if p is not me:
            enqueue(db, p.user_id, "game_resumed", _note_payload(game, from_name=display_name(me) if me else None),
                    f"game_resumed:{game.id}:{p.user_id}:{since.isoformat()}", game.id)
