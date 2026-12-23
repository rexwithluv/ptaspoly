"""The game wall: plain-text messages between the players of a game.

Messages are only shown in the app (an unread counter, no push or e-mail), except for whoever is
mentioned with "@nick" (#217, see mentions.py). Text is stored and returned as plain text; the client
never renders it as HTML. Deleting a message erases its text.

Moderation (#130): a message the administration hid shows as removed to everyone, and the messages
of someone you blocked are left out of your wall (only yours: the others still see them).

Images (#253): a message can carry one picture, with or without text. It is stored in the database
(game_message_images, see services/images.py), served only to the people seated at the table and
erased with its message; retention empties it some days after the game ends (it shows as expired,
see retention.expire_chat_images). Limits: IMAGES_PER_GAME pictures kept per game, IMAGES_PER_DAY a person can
send in a day and IMAGES_BURST in a few minutes, on top of the usual PER_MINUTE messages; and all the
pictures together take at most PTASPOLY_CHAT_IMAGES_MAX_MB (they go into every backup too).
"""

from __future__ import annotations

import unicodedata
from datetime import timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, aliased

from ..db import utcnow
from ..models import Game, GameMessage, GameMessageImage, GameParticipant, User, UserBlock
from ..security import check_rate_limit
from ..settings import get_settings
from . import images
from .games import bump_activity, error, participant_of
from .mentions import notify_mentions

MAX_LENGTH = 500
PER_MINUTE = 12
IMAGES_PER_GAME = 50  # pictures kept in one game (deleted ones do not count)
IMAGES_PER_DAY = 20  # pictures one person can send in 24 hours, in all their games
IMAGES_BURST = (5, 600)  # at most 5 pictures in 10 minutes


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


def image_info(img: GameMessageImage | None) -> dict[str, Any] | None:
    """What the wall says about a picture (the bytes come from their own endpoint)."""
    if img is None:
        return None
    return {"width": img.width, "height": img.height, "type": img.content_type, "expired": img.expired_at is not None}


def images_of(db: Session, ids: list[int]) -> dict[int, GameMessageImage]:
    """The pictures of these messages, without loading their bytes."""
    if not ids:
        return {}
    rows = db.execute(select(GameMessageImage.message_id, GameMessageImage.width, GameMessageImage.height,
                             GameMessageImage.content_type, GameMessageImage.expired_at)
                      .where(GameMessageImage.message_id.in_(ids)))
    return {r.message_id: GameMessageImage(width=r.width, height=r.height, content_type=r.content_type,
                                           expired_at=r.expired_at) for r in rows}


def serialize(m: GameMessage, me: GameParticipant | None, image: GameMessageImage | None = None) -> dict[str, Any]:
    """`image` only reaches the people seated at the table (not someone looking at an open room)."""
    gone = m.deleted_at is not None or m.hidden_at is not None
    return {
        "id": m.id,
        "author": m.participant_id,
        "text": None if gone else m.text,
        "image": None if gone or me is None else image_info(image),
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
    pictures = images_of(db, [m.id for m in rows if m.deleted_at is None and m.hidden_at is None]) if me else {}
    return [serialize(m, me, pictures.get(m.id)) for m in rows]


def _image_limits(db: Session, game: Game, user: User, size: int) -> None:
    room = get_settings().chat_images_max_mb * 1024 * 1024
    stored = db.scalar(select(func.coalesce(func.sum(GameMessageImage.size), 0))) or 0
    if stored + size > room:
        raise error("image_storage_full", status.HTTP_409_CONFLICT)
    if game.finished_at is not None or game.archived_at is not None:
        # a game that is over keeps its pictures for a while only (retention): no new ones then
        ended = max(d for d in (game.finished_at, game.archived_at) if d is not None)
        if ended < utcnow() - timedelta(days=get_settings().retention_chat_image_days):
            raise error("image_game_over", status.HTTP_409_CONFLICT)
    kept = db.scalar(select(func.count()).select_from(GameMessageImage).where(
        GameMessageImage.game_id == game.id, GameMessageImage.expired_at.is_(None)))
    if (kept or 0) >= IMAGES_PER_GAME:
        raise error("image_limit_game", status.HTTP_409_CONFLICT)
    check_rate_limit(db, f"wall-image:{user.id}", *IMAGES_BURST)
    try:
        check_rate_limit(db, f"wall-image-day:{user.id}", IMAGES_PER_DAY, 86400)
    except HTTPException as e:
        raise error("image_limit_day", status.HTTP_429_TOO_MANY_REQUESTS) from e


def post_message(db: Session, game: Game, user: User, text: str, image: bytes | None = None) -> GameMessage:
    """A message with text, a picture or both. The picture is checked and cleaned (services/images.py)."""
    me = _member(game, user)
    if game.status == "abandoned":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    text = clean(text)
    picture = None
    if image is not None:
        try:
            picture = images.clean(image)
        except images.BadImage as e:
            if str(e) == "too_big":
                raise error("image_too_big", status.HTTP_413_CONTENT_TOO_LARGE) from e
            raise error("image_invalid", status.HTTP_422_UNPROCESSABLE_CONTENT) from e
    if not text and picture is None:
        raise error("message_empty")
    if picture is not None:
        _image_limits(db, game, user, len(picture.data))
    check_rate_limit(db, f"wall:{user.id}", PER_MINUTE, 60)
    message = GameMessage(game_id=game.id, participant_id=me.id, text=text)
    db.add(message)
    db.flush()
    if picture is not None:
        db.add(GameMessageImage(message_id=message.id, game_id=game.id, content_type=picture.content_type,
                                width=picture.width, height=picture.height, size=len(picture.data), data=picture.data))
        db.flush()
    me.last_read_message_id = message.id  # your own message is read
    notify_mentions(db, game, me, message)
    bump_activity(db, game)
    return message


def image_of(db: Session, message_id: int) -> GameMessageImage | None:
    return db.scalar(select(GameMessageImage).where(GameMessageImage.message_id == message_id))


def get_image(db: Session, game: Game, user: User, message_id: int) -> GameMessageImage:
    """The picture of a message, for someone seated at the table who can read that message now."""
    _member(game, user)
    message = db.get(GameMessage, message_id)
    if (message is None or message.game_id != game.id or message.deleted_at is not None
            or message.hidden_at is not None or message.participant_id in blocked_seats(db, game, user)):
        raise error("message_not_found", status.HTTP_404_NOT_FOUND)
    picture = image_of(db, message.id)
    if picture is None or picture.data is None:
        raise error("image_not_found", status.HTTP_404_NOT_FOUND)
    return picture


def erase_image(db: Session, message_id: int) -> bool:
    """Delete the picture of a message for good. True when there was one."""
    result = db.execute(delete(GameMessageImage).where(GameMessageImage.message_id == message_id))
    return (result.rowcount or 0) > 0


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
        erase_image(db, message.id)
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


def unread_by_game(db: Session, user: User, game_ids: list[int]) -> dict[int, int]:
    """`unread_messages` for many games at once, by game id (a game with nothing new is missing)."""
    if not game_ids:
        return {}
    author = aliased(GameParticipant)
    blocked = select(UserBlock.blocked_id).where(UserBlock.blocker_id == user.id)
    return {game_id: n for game_id, n in db.execute(
        select(GameMessage.game_id, func.count())
        .join(GameParticipant, GameParticipant.game_id == GameMessage.game_id)
        .join(author, author.id == GameMessage.participant_id)
        .where(
            GameParticipant.user_id == user.id, GameParticipant.game_id.in_(game_ids),
            GameMessage.id > GameParticipant.last_read_message_id,
            GameMessage.participant_id != GameParticipant.id,
            GameMessage.deleted_at.is_(None), GameMessage.hidden_at.is_(None),
            author.user_id.is_(None) | author.user_id.not_in(blocked),
        )
        .group_by(GameMessage.game_id)
    )}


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
