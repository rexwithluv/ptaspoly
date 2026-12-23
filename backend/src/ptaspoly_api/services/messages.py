"""The game wall: plain-text messages between the players of a game.

Messages are only shown in the app (an unread counter, no push or e-mail), except for whoever is
mentioned with "@nick" (#217, see mentions.py). Text is stored and returned as plain text; the client
never renders it as HTML. Deleting a message erases its text.

Moderation (#130): a message the administration hid shows as removed to everyone, and the messages
of someone you blocked are left out of your wall (only yours: the others still see them).
"""

from __future__ import annotations

import unicodedata
from typing import Any

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import Game, GameMessage, GameParticipant, User, UserBlock
from ..security import check_rate_limit
from .games import bump_activity, error, participant_of
from .mentions import notify_mentions

MAX_LENGTH = 500
PER_MINUTE = 12


def clean(text: str) -> str:
    """Trim, drop control characters (keeping new lines) and collapse runs of blank lines."""
    text = "".join(c for c in text if c == "\n" or unicodedata.category(c)[0] != "C")
    lines = [line.rstrip() for line in text.strip().splitlines()]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out)[:MAX_LENGTH]


def _member(game: Game, user: User) -> GameParticipant:
    me = participant_of(game, user)
    if me is None:
        raise error("not_in_game", status.HTTP_403_FORBIDDEN)
    return me


def serialize(m: GameMessage, me: GameParticipant | None) -> dict[str, Any]:
    gone = m.deleted_at is not None or m.hidden_at is not None
    return {
        "id": m.id,
        "author": m.participant_id,
        "text": None if gone else m.text,
        "deleted": gone,
        "hidden": m.hidden_at is not None,  # removed by the administration
        "mine": me is not None and m.participant_id == me.id,
        "created_at": m.created_at.isoformat(),
    }


def list_messages(
    db: Session, game: Game, user: User, after: int = 0, before: int | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    me = participant_of(game, user)
    stmt = select(GameMessage).where(GameMessage.game_id == game.id, GameMessage.id > after)
    muted = blocked_seats(db, game, user)
    if muted:
        stmt = stmt.where(GameMessage.participant_id.not_in(muted))
    if before is not None:
        stmt = stmt.where(GameMessage.id < before)
    if after and before is None:
        rows = list(db.scalars(stmt.order_by(GameMessage.id).limit(limit)))  # newer than what you have
    else:
        rows = list(db.scalars(stmt.order_by(GameMessage.id.desc()).limit(limit)))[::-1]  # the latest ones
    return [serialize(m, me) for m in rows]


def post_message(db: Session, game: Game, user: User, text: str) -> GameMessage:
    me = _member(game, user)
    if game.status == "abandoned":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    text = clean(text)
    if not text:
        raise error("message_empty")
    check_rate_limit(db, f"wall:{user.id}", PER_MINUTE, 60)
    message = GameMessage(game_id=game.id, participant_id=me.id, text=text)
    db.add(message)
    db.flush()
    me.last_read_message_id = message.id  # your own message is read
    notify_mentions(db, game, me, message)
    bump_activity(db, game)
    return message


def delete_message(db: Session, game: Game, user: User, message_id: int) -> GameMessage:
    me = _member(game, user)
    message = db.get(GameMessage, message_id)
    if message is None or message.game_id != game.id:
        raise error("message_not_found", status.HTTP_404_NOT_FOUND)
    if message.participant_id != me.id:
        raise error("not_your_message", status.HTTP_403_FORBIDDEN)
    if message.deleted_at is None:
        message.deleted_at = utcnow()
        message.text = ""
        bump_activity(db, game)
    return message


def mark_read(db: Session, game: Game, user: User, message_id: int) -> None:
    me = _member(game, user)
    latest = db.scalar(select(func.max(GameMessage.id)).where(GameMessage.game_id == game.id)) or 0
    me.last_read_message_id = max(me.last_read_message_id or 0, min(message_id, latest))


def blocked_seats(db: Session, game: Game, user: User) -> list[int]:
    """The seats in this game of people the user blocked: their messages are not shown to them."""
    others = {p.user_id: p.id for p in game.participants if p.user_id is not None and p.user_id != user.id}
    if not others:
        return []
    blocked = db.scalars(select(UserBlock.blocked_id).where(
        UserBlock.blocker_id == user.id, UserBlock.blocked_id.in_(list(others))))
    return [others[uid] for uid in blocked]


def unread_messages(db: Session, game: Game, me: GameParticipant) -> int:
    stmt = select(func.count()).select_from(GameMessage).where(
        GameMessage.game_id == game.id,
        GameMessage.id > (me.last_read_message_id or 0),
        GameMessage.participant_id != me.id,
        GameMessage.deleted_at.is_(None),
        GameMessage.hidden_at.is_(None),
    )
    muted = blocked_seats(db, game, me.user) if me.user else []
    if muted:
        stmt = stmt.where(GameMessage.participant_id.not_in(muted))
    return db.scalar(stmt) or 0
