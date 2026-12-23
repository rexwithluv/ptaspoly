"""Friends (#26): requests, friends, blocks and inviting friends to a room.

People find each other by @nick or by a friend code they share, never by e-mail. A block is
silent: the blocked person is not told, their requests simply never arrive and they cannot
invite you to games. Since #130 you do not see their wall messages either, and you do not meet
in public rooms (neither is listed for the other, nor can join the other's).
"""

from __future__ import annotations

from typing import Any

from fastapi import status
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import Friendship, Game, GameParticipant, LobbyRemoval, User, UserBlock
from ..notifications.dispatcher import enqueue
from ..security import new_code
from .games import GameSettings, _add_participant, error, participant_of

MAX_FRIENDS = 300
MAX_PENDING_SENT = 30  # requests waiting for an answer at the same time
MAX_BLOCKS = 500
SUGGESTIONS = 6
FRIEND_CODE_LENGTH = 8


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def friendship_between(db: Session, a: int, b: int) -> Friendship | None:
    lo, hi = _pair(a, b)
    return db.scalar(select(Friendship).where(Friendship.user_a == lo, Friendship.user_b == hi))


def blocked_either_way(db: Session, a: int, b: int) -> bool:
    return bool(db.scalar(select(UserBlock.id).where(or_(
        and_(UserBlock.blocker_id == a, UserBlock.blocked_id == b),
        and_(UserBlock.blocker_id == b, UserBlock.blocked_id == a),
    ))))


def has_blocked(db: Session, blocker: int, blocked: int) -> bool:
    return bool(db.scalar(select(UserBlock.id).where(UserBlock.blocker_id == blocker, UserBlock.blocked_id == blocked)))


def blocked_either_way_ids(db: Session, user_id: int) -> set[int]:
    """Everyone the user blocked or who blocked them: they do not meet in public rooms (#130)."""
    out = set(db.scalars(select(UserBlock.blocked_id).where(UserBlock.blocker_id == user_id)))
    return out | set(db.scalars(select(UserBlock.blocker_id).where(UserBlock.blocked_id == user_id)))


def _mine(user_id: int):
    return or_(Friendship.user_a == user_id, Friendship.user_b == user_id)


def friend_ids(db: Session, user_id: int) -> set[int]:
    rows = db.scalars(select(Friendship).where(_mine(user_id), Friendship.accepted_at.is_not(None)))
    return {f.other(user_id) for f in rows}


def are_friends(db: Session, a: int, b: int) -> bool:
    f = friendship_between(db, a, b)
    return bool(f and f.accepted_at)


def ensure_friend_code(db: Session, user: User) -> str:
    if not user.friend_code:
        rotate_friend_code(db, user)
    return user.friend_code or ""


def rotate_friend_code(db: Session, user: User) -> str:
    for _ in range(10):
        code = new_code(FRIEND_CODE_LENGTH)
        if not db.scalar(select(User.id).where(User.friend_code == code)):
            user.friend_code = code
            return code
    raise error("try_again", status.HTTP_503_SERVICE_UNAVAILABLE)  # pragma: no cover


def person(u: User) -> dict[str, Any]:
    """What a friend (or someone you look up) sees of you: never the e-mail."""
    return {
        "id": u.id, "name": u.display_name, "username": u.username, "address": u.address,
        "pronouns": u.pronouns, "piece": u.piece, "color": u.avatar_color,
    }


def find_person(db: Session, me: User, nick: str | None, code: str | None) -> User:
    """Exactly one person by @nick or friend code; never a list, so nobody can browse accounts."""
    target = None
    if code:
        target = db.scalar(select(User).where(User.friend_code == code.strip().upper()))
    elif nick:
        target = db.scalar(select(User).where(User.username == nick.strip().lstrip("@").lower()))
    if target is None or target.disabled_at is not None or has_blocked(db, target.id, me.id):
        # someone who blocked you looks exactly like someone who does not exist
        raise error("person_not_found", status.HTTP_404_NOT_FOUND)
    return target


def relation(db: Session, me: User, other: User) -> str:
    """How you stand with someone: yourself, friend, sent, received, blocked or none."""
    if other.id == me.id:
        return "yourself"
    if has_blocked(db, me.id, other.id):
        return "blocked"
    f = friendship_between(db, me.id, other.id)
    if f is None:
        return "none"
    if f.accepted_at:
        return "friend"
    return "sent" if f.requested_by == me.id else "received"


def send_request(db: Session, me: User, target: User) -> Friendship:
    if target.id == me.id:
        raise error("cannot_befriend_yourself")
    if has_blocked(db, me.id, target.id):
        raise error("you_blocked_them", status.HTTP_409_CONFLICT)
    existing = friendship_between(db, me.id, target.id)
    if existing is not None:
        if existing.accepted_at:
            raise error("already_friends", status.HTTP_409_CONFLICT)
        if existing.requested_by == me.id:
            return existing  # sending it twice is harmless
        return accept(db, me, existing)  # they had already asked you: you are friends now
    if len(friend_ids(db, me.id)) >= MAX_FRIENDS:
        raise error("too_many_friends", status.HTTP_409_CONFLICT, max=MAX_FRIENDS)
    pending = db.scalar(select(func.count()).select_from(Friendship).where(
        Friendship.requested_by == me.id, Friendship.accepted_at.is_(None)))
    if (pending or 0) >= MAX_PENDING_SENT:
        raise error("too_many_requests_pending", status.HTTP_409_CONFLICT, max=MAX_PENDING_SENT)
    lo, hi = _pair(me.id, target.id)
    f = Friendship(user_a=lo, user_b=hi, requested_by=me.id)
    try:
        with db.begin_nested():
            db.add(f)
    except IntegrityError:  # both asked at the same moment
        f = friendship_between(db, me.id, target.id)
        assert f is not None
        return f
    if not has_blocked(db, target.id, me.id):
        enqueue(db, target.id, "friend_request", {"from_name": me.display_name},
                f"friend_request:{f.id}")
    return f


def _own(db: Session, me: User, friendship_id: int) -> Friendship:
    f = db.get(Friendship, friendship_id)
    if f is None or me.id not in (f.user_a, f.user_b):
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    return f


def accept(db: Session, me: User, f: Friendship) -> Friendship:
    if f.accepted_at:
        return f
    if f.requested_by == me.id:
        raise error("cannot_accept_own_request", status.HTTP_409_CONFLICT)
    if has_blocked(db, me.id, f.other(me.id)):
        raise error("you_blocked_them", status.HTTP_409_CONFLICT)
    if len(friend_ids(db, me.id)) >= MAX_FRIENDS:
        raise error("too_many_friends", status.HTTP_409_CONFLICT, max=MAX_FRIENDS)
    f.accepted_at = utcnow()
    enqueue(db, f.requested_by, "friend_accepted", {"from_name": me.display_name}, f"friend_accepted:{f.id}")
    return f


def accept_by_id(db: Session, me: User, friendship_id: int) -> Friendship:
    return accept(db, me, _own(db, me, friendship_id))


def remove(db: Session, me: User, friendship_id: int) -> None:
    """Reject a request, cancel your own, or stop being friends: the other person is not told."""
    db.delete(_own(db, me, friendship_id))


def block(db: Session, me: User, target: User) -> UserBlock:
    if target.id == me.id:
        raise error("cannot_block_yourself")
    existing = db.scalar(select(UserBlock).where(UserBlock.blocker_id == me.id, UserBlock.blocked_id == target.id))
    if existing:
        return existing
    count = db.scalar(select(func.count()).select_from(UserBlock).where(UserBlock.blocker_id == me.id))
    if (count or 0) >= MAX_BLOCKS:
        raise error("too_many_blocks", status.HTTP_409_CONFLICT, max=MAX_BLOCKS)
    f = friendship_between(db, me.id, target.id)
    if f is not None:
        db.delete(f)
    b = UserBlock(blocker_id=me.id, blocked_id=target.id)
    db.add(b)
    return b


def unblock(db: Session, me: User, block_id: int) -> None:
    b = db.get(UserBlock, block_id)
    if b is None or b.blocker_id != me.id:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    db.delete(b)


def played_together(db: Session, a: int, b: int) -> bool:
    mine = select(GameParticipant.game_id).where(GameParticipant.user_id == a)
    return bool(db.scalar(select(GameParticipant.id).where(
        GameParticipant.game_id.in_(mine), GameParticipant.user_id == b).limit(1)))


def suggestions(db: Session, me: User, limit: int = SUGGESTIONS) -> list[dict[str, Any]]:
    """People you have played with who are not your friends yet, most shared games first."""
    mine = select(GameParticipant.game_id).where(GameParticipant.user_id == me.id)
    rows = db.execute(
        select(GameParticipant.user_id, func.count(func.distinct(GameParticipant.game_id)).label("n"))
        .join(User, User.id == GameParticipant.user_id)
        .where(GameParticipant.game_id.in_(mine), GameParticipant.user_id != me.id, User.disabled_at.is_(None))
        .group_by(GameParticipant.user_id)
        .order_by(func.count(func.distinct(GameParticipant.game_id)).desc(), GameParticipant.user_id)
    ).all()
    related = {f.other(me.id) for f in db.scalars(select(Friendship).where(_mine(me.id)))}
    blocked = set(db.scalars(select(UserBlock.blocked_id).where(UserBlock.blocker_id == me.id)))
    blocked |= set(db.scalars(select(UserBlock.blocker_id).where(UserBlock.blocked_id == me.id)))
    chosen = [(user_id, n) for user_id, n in rows if user_id not in related and user_id not in blocked][:limit]
    people = _people(db, {user_id for user_id, _ in chosen})
    return [{**person(people[user_id]), "games_together": int(n)} for user_id, n in chosen if user_id in people]


def requests_waiting(db: Session, me: User) -> int:
    """Requests you received and have not answered (the number next to «Amigos»), not counting people you blocked."""
    blocked = select(UserBlock.blocked_id).where(UserBlock.blocker_id == me.id)
    return int(db.scalar(select(func.count(Friendship.id)).where(
        _mine(me.id), Friendship.accepted_at.is_(None), Friendship.requested_by != me.id,
        Friendship.requested_by.not_in(blocked),
    )) or 0)


def _people(db: Session, ids: set[int]) -> dict[int, User]:
    """Many accounts at once, by id."""
    return {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}


def overview(db: Session, me: User) -> dict[str, Any]:
    """Everything the Friends screen shows."""
    friends, received, sent = [], [], []
    friendships = db.scalars(select(Friendship).where(_mine(me.id)).order_by(Friendship.id)).all()
    my_blocks = db.scalars(select(UserBlock).where(UserBlock.blocker_id == me.id).order_by(UserBlock.id)).all()
    blocked_by_me = {b.blocked_id for b in my_blocks}
    people = _people(db, {f.other(me.id) for f in friendships} | blocked_by_me)
    for f in friendships:
        other = people.get(f.other(me.id))
        if other is None:
            continue
        row = {"friendship_id": f.id, "since": (f.accepted_at or f.created_at).isoformat(), **person(other)}
        if f.accepted_at:
            friends.append(row)
        elif f.requested_by == me.id:
            sent.append(row)
        elif other.id not in blocked_by_me:
            received.append(row)
    friends.sort(key=lambda r: r["name"].lower())
    blocks = []
    for b in my_blocks:
        u = people.get(b.blocked_id)
        if u is not None:
            blocks.append({"block_id": b.id, **person(u)})
    return {
        "code": ensure_friend_code(db, me),
        "friends": friends,
        "received": received,
        "sent": sent,
        "blocked": blocks,
        "suggestions": suggestions(db, me),
        "limits": {"friends": MAX_FRIENDS, "pending_sent": MAX_PENDING_SENT},
    }


def invite_to_game(db: Session, game: Game, me: User, user_ids: list[int]) -> list[int]:
    """Seat friends in a room that has not started; each one gets a notice and can leave.

    Returns the ids actually added. Someone who is not your friend, blocked you, was removed from
    the room, or is already in it is skipped without saying why.
    """
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    if participant_of(game, me) is None:
        raise error("not_in_game", status.HTTP_403_FORBIDDEN)
    max_players = GameSettings.model_validate(game.settings).max_players
    friends = friend_ids(db, me.id)
    present = {p.user_id for p in game.participants}
    removed = set(db.scalars(select(LobbyRemoval.user_id).where(LobbyRemoval.game_id == game.id)))
    added = []
    for uid in dict.fromkeys(user_ids):
        if len(game.participants) >= max_players:
            if not added:
                raise error("game_full", status.HTTP_409_CONFLICT)
            break
        if uid not in friends or uid in present or uid in removed or blocked_either_way(db, me.id, uid):
            continue
        friend = db.get(User, uid)
        if friend is None or friend.disabled_at is not None:
            continue
        _add_participant(db, game, friend, None)
        present.add(uid)
        added.append(uid)
        enqueue(db, uid, "friend_invite",
                {"game_public_id": game.public_id, "game_name": game.name, "from_name": me.display_name},
                f"friend_invite:{game.id}:{uid}", game.id)
    if added:
        game.version += 1
        game.activity = (game.activity or 0) + 1
    return added


def forget(db: Session, user: User) -> None:
    """Account deletion: friendships and blocks in both directions go with it."""
    db.execute(delete(Friendship).where(_mine(user.id)))
    db.execute(delete(UserBlock).where(or_(UserBlock.blocker_id == user.id, UserBlock.blocked_id == user.id)))


def export(db: Session, user: User) -> dict[str, Any]:
    out: dict[str, Any] = {"friend_code": user.friend_code, "friends": [], "requests": [], "blocked": []}
    friendships = db.scalars(select(Friendship).where(_mine(user.id)).order_by(Friendship.id)).all()
    blocks = db.scalars(select(UserBlock).where(UserBlock.blocker_id == user.id)).all()
    people = _people(db, {f.other(user.id) for f in friendships} | {b.blocked_id for b in blocks})
    for f in friendships:
        other = people.get(f.other(user.id))
        name = other.display_name if other else None
        if f.accepted_at:
            out["friends"].append({"name": name, "since": f.accepted_at.isoformat()})
        else:
            out["requests"].append({"name": name, "sent_by_me": f.requested_by == user.id,
                                    "at": f.created_at.isoformat()})
    for b in blocks:
        other = people.get(b.blocked_id)
        out["blocked"].append({"name": other.display_name if other else None, "at": b.created_at.isoformat()})
    return out
