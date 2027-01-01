"""«The game is still here»: a notice now and then for whoever has drifted away.

Two kinds, each with several wordings that take turns:

- ``come_back``: no game for a good while, and the app not opened lately.
- ``autopilot_reminder``: the bank has been playing their turns in a game for days.

Few and further apart each time, and then silence: STEPS are the days since the last game ended (or
since autopilot came on) at which one may go. Nothing else is kept but ``users.nudged_at``, when the
last one of either kind was written: steps that went by meanwhile are not made up for. Playing again
starts the count over. Only the last of each may go by e-mail, if it cannot reach a device. Somebody on holiday hears nothing, and nobody hears anything at night.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import Game, GameParticipant, Notification, User
from ..notifications.dispatcher import enqueue

STEPS = {"come_back": (14, 45, 90), "autopilot_reminder": (7, 21, 45)}  # days
VARIANTS = {"come_back": 5, "autopilot_reminder": 4}  # wordings of each kind in i18n/*.json, from 1
GAP = timedelta(days=7)  # between any two of these for the same person
NOT_SEEN = timedelta(days=2)  # whoever opened the app more recently than this knows it is here
DAYTIME = range(11, 21)  # the hours, where they live, at which one may go


def _has_game(user_id):
    """A seat in a room or a running game (practice and archived games do not count)."""
    return (
        select(GameParticipant.id).join(Game, Game.id == GameParticipant.game_id)
        .where(GameParticipant.user_id == user_id, Game.status.in_(("lobby", "active")),
               Game.practice.is_(False), Game.archived_at.is_(None))
        .exists()
    )


def _on_autopilot():
    return (
        GameParticipant.autopilot.is_(True), GameParticipant.status.in_(("active", "dormant")),
        Game.status == "active", Game.practice.is_(False), Game.archived_at.is_(None),
    )


def _is_daytime(user: User, now: datetime) -> bool:
    try:
        tz = ZoneInfo(user.timezone or "Europe/Madrid")
    except Exception:  # unknown zone
        tz = ZoneInfo("Europe/Madrid")
    return now.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz).hour in DAYTIME


def due_step(kind: str, since: datetime, nudged_at: datetime | None, now: datetime) -> int | None:
    """The last step that has gone by since ``since``, unless something was sent after it; else None."""
    passed = [i for i, days in enumerate(STEPS[kind]) if since + timedelta(days=days) <= now]
    if not passed or (nudged_at and nudged_at >= since + timedelta(days=STEPS[kind][passed[-1]])):
        return None
    return passed[-1]


def still_true(db: Session, note: Notification) -> bool:
    """Checked when it goes out: it may have waited for the quiet hours to end."""
    if note.kind == "come_back":
        return not db.scalar(select(_has_game(note.user_id)))
    return db.scalar(
        select(GameParticipant.id).join(Game, Game.id == GameParticipant.game_id)
        .where(GameParticipant.user_id == note.user_id, GameParticipant.game_id == note.game_id, *_on_autopilot())
    ) is not None


def remind(db: Session, now: datetime | None = None) -> int:
    """Write the notices that are due. Returns how many."""
    now = now or utcnow()
    may_hear = (
        User.disabled_at.is_(None),
        or_(User.away_until.is_(None), User.away_until <= now),
        or_(User.nudged_at.is_(None), User.nudged_at <= now - GAP),
    )
    # user id -> (kind, step, game); a game on autopilot goes first, the one that has been so the longest
    due: dict[int, tuple[str, int, Game | None]] = {}
    seats = db.execute(
        select(User, GameParticipant.autopilot_since, Game)
        .join(GameParticipant, GameParticipant.user_id == User.id).join(Game, Game.id == GameParticipant.game_id)
        .where(*may_hear, *_on_autopilot(),
               GameParticipant.autopilot_since <= now - timedelta(days=STEPS["autopilot_reminder"][0]))
        .order_by(GameParticipant.autopilot_since, GameParticipant.id)
    ).all()
    for user, since, game in seats:
        step = due_step("autopilot_reminder", since, user.nudged_at, now)
        if step is not None and user.id not in due and _is_daytime(user, now):
            due[user.id] = ("autopilot_reminder", step, game)

    last_game = (
        select(func.max(func.coalesce(Game.finished_at, GameParticipant.joined_at)))
        .join(GameParticipant, GameParticipant.game_id == Game.id)
        .where(GameParticipant.user_id == User.id, Game.practice.is_(False))
        .correlate(User).scalar_subquery()
    )
    idle = db.execute(
        select(User, last_game)
        .where(*may_hear, ~_has_game(User.id),
               User.created_at <= now - timedelta(days=STEPS["come_back"][0]),
               or_(User.last_seen_at.is_(None), User.last_seen_at <= now - NOT_SEEN))
    ).all()
    for user, last in idle:
        step = due_step("come_back", last or user.created_at, user.nudged_at, now)
        if step is not None and _is_daytime(user, now):
            due[user.id] = ("come_back", step, None)

    sent = 0
    for user_id, (kind, step, game) in due.items():
        user = db.scalar(select(User).where(User.id == user_id, *may_hear).with_for_update(skip_locked=True))
        if user is None:  # another worker got there first
            continue
        # people start at different wordings, and two in a row are never the same
        payload = {"variant": (user.id + step) % VARIANTS[kind] + 1, "last": step == len(STEPS[kind]) - 1}
        if game is not None:
            payload |= {"game_public_id": game.public_id, "game_name": game.name}
        user.nudged_at = now
        if enqueue(db, user.id, kind, payload, f"{kind}:{user.id}:{now:%Y%m%d}", game.id if game else None):
            sent += 1
    db.commit()
    return sent
