"""Reports and moderation (#130): tell the administration about a wall message or a person.

Anyone signed in can report what they can read: a wall message of a game they can see, or a
person they have met (a friend, a request, someone they played or waited with). The reported
person is never told. Administrators get a notice (at most one a day) and a queue in the panel,
where they resolve or dismiss each report, hide messages and disable accounts.
"""

from __future__ import annotations

from typing import Any

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import REPORT_STATUSES, Game, GameMessage, GameMessageImage, GameParticipant, Report, User
from ..notifications.dispatcher import enqueue
from . import friends as friends_svc
from . import messages as messages_svc
from .games import bump_activity, display_name, error, participant_of

MAX_DETAILS = 300
PER_DAY = 20  # reports one person can send in a day
# what an administrator did about a report
ACTIONS = ("none", "message_hidden", "account_disabled", "warned", "other")
PAGE = 50


def open_count(db: Session) -> int:
    return int(db.scalar(select(func.count()).select_from(Report).where(Report.status == "open")) or 0)


def _tell_admins(db: Session) -> None:
    """At most one notice a day per admin: «there are N reports waiting»."""
    now, n = utcnow(), open_count(db)
    admins = db.scalars(select(User.id).where(User.is_admin.is_(True), User.disabled_at.is_(None))).all()
    for admin_id in admins:
        enqueue(db, admin_id, "reports", {"n": n}, f"reports:{admin_id}:{now.date().isoformat()}")


def _readable_message(db: Session, me: User, message_id: int) -> tuple[GameMessage, Game, GameParticipant]:
    """A wall message the person can read now (same rule as the wall itself), else «not found»."""
    message = db.get(GameMessage, message_id)
    game = db.get(Game, message.game_id) if message else None
    if message is None or game is None or message.deleted_at is not None or message.hidden_at is not None:
        raise error("message_not_found", status.HTTP_404_NOT_FOUND)
    if game.status != "lobby" and participant_of(game, me) is None:
        raise error("message_not_found", status.HTTP_404_NOT_FOUND)
    author = db.get(GameParticipant, message.participant_id)
    if author is None:  # pragma: no cover - the seat goes with its messages
        raise error("message_not_found", status.HTTP_404_NOT_FOUND)
    return message, game, author


def _known_person(db: Session, me: User, user_id: int) -> User:
    """Someone the person has met: on their friends lists or at a table (even a room that waited)."""
    target = db.get(User, user_id)
    if target is None or (friends_svc.friendship_between(db, me.id, user_id) is None
                          and not friends_svc.played_together(db, me.id, user_id)):
        raise error("person_not_found", status.HTTP_404_NOT_FOUND)
    return target


def create(db: Session, me: User, kind: str, target_id: int, reason: str, details: str | None) -> Report:
    """Record a report. Sending the same one again while it is open changes nothing."""
    details = (details or "").strip()[:MAX_DETAILS] or None
    game_id, excerpt = None, None
    if kind == "wall_message":
        message, game, author = _readable_message(db, me, target_id)
        if author.user_id == me.id:
            raise error("cannot_report_yourself")
        target_user_id, game_id, excerpt = author.user_id, game.id, message.text
    else:
        if target_id == me.id:
            raise error("cannot_report_yourself")
        target_user_id = _known_person(db, me, target_id).id
    existing = db.scalar(select(Report).where(
        Report.reporter_id == me.id, Report.target_kind == kind, Report.target_id == target_id, Report.status == "open"))
    if existing is not None:
        return existing
    report = Report(reporter_id=me.id, target_kind=kind, target_id=target_id, target_user_id=target_user_id,
                    game_id=game_id, reason=reason, details=details, excerpt=excerpt, status="open")
    db.add(report)
    db.flush()
    _tell_admins(db)
    return report


# ------------------------------------------------------------------ administration


def _person(u: User | None) -> dict[str, Any] | None:
    if u is None:
        return None
    return {"id": u.id, "name": u.display_name, "username": u.username, "disabled": u.disabled_at is not None,
            "is_admin": u.is_admin}


def serialize(db: Session, r: Report, admin: User) -> dict[str, Any]:
    def iso(d):
        return d.isoformat() if d else None

    message = None
    if r.target_kind == "wall_message":
        m = db.get(GameMessage, r.target_id)
        game = db.get(Game, r.game_id) if r.game_id else None
        author = db.get(GameParticipant, m.participant_id) if m else None
        message = {
            "id": r.target_id,
            "text": r.excerpt,  # as it was when reported
            "game_id": game.public_id if game else None,
            "game_name": game.name if game else None,
            "author": display_name(author, admin.locale) if author else None,
            "exists": m is not None,
            "deleted": bool(m and m.deleted_at),
            "hidden": bool(m and m.hidden_at),
            # its picture (#253), shown to the administration only through a reported message
            "image": messages_svc.image_info(messages_svc.images_of(db, [m.id]).get(m.id)) if m else None,
        }
    resolver = db.get(User, r.resolved_by) if r.resolved_by else None
    same = db.scalar(select(func.count()).select_from(Report).where(
        Report.target_user_id == r.target_user_id, Report.id != r.id)) if r.target_user_id else 0
    return {
        "id": r.id,
        "kind": r.target_kind,
        "target_id": r.target_id,
        "reason": r.reason,
        "details": r.details,
        "status": r.status,
        "created_at": iso(r.created_at),
        "reporter": _person(db.get(User, r.reporter_id) if r.reporter_id else None),
        "reported": _person(db.get(User, r.target_user_id) if r.target_user_id else None),
        "other_reports_about_them": int(same or 0),
        "message": message,
        "resolved_by": resolver.display_name if resolver else None,
        "resolved_at": iso(r.resolved_at),
        "action": r.action,
    }


def listing(db: Session, admin: User, which: str, offset: int) -> dict[str, Any]:
    """One page of reports with the chosen status (open: oldest first; the rest: newest first)."""
    counts = dict(db.execute(select(Report.status, func.count()).group_by(Report.status)).all())
    stmt = select(Report)
    if which != "all":
        stmt = stmt.where(Report.status == which)
    order = (Report.created_at.asc(), Report.id.asc()) if which == "open" else (Report.created_at.desc(), Report.id.desc())
    rows = db.scalars(stmt.order_by(*order).offset(offset).limit(PAGE + 1)).all()
    return {
        "counts": {s: int(counts.get(s, 0)) for s in REPORT_STATUSES},
        "reports": [serialize(db, r, admin) for r in rows[:PAGE]],
        "more": len(rows) > PAGE,
    }


def get_report(db: Session, report_id: int) -> Report:
    report = db.scalar(select(Report).where(Report.id == report_id).with_for_update())
    if report is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    return report


def close(report: Report, admin: User, new_status: str, action: str | None) -> None:
    if report.status != "open":
        raise error("report_closed", status.HTTP_409_CONFLICT)
    report.status, report.action = new_status, action
    report.resolved_by, report.resolved_at = admin.id, utcnow()


def close_open_about(db: Session, admin: User, action: str, *, message_id: int | None = None,
                     user_id: int | None = None) -> int:
    """Resolve every open report a moderation action answers (a hidden message, a disabled account)."""
    stmt = update(Report).where(Report.status == "open")
    if message_id is not None:
        stmt = stmt.where(Report.target_kind == "wall_message", Report.target_id == message_id)
    else:
        stmt = stmt.where(Report.target_user_id == user_id)
    result = db.execute(stmt.values(status="resolved", action=action, resolved_by=admin.id, resolved_at=utcnow()))
    return max(result.rowcount or 0, 0)


def get_message(db: Session, message_id: int) -> GameMessage:
    message = db.get(GameMessage, message_id)
    if message is None:
        raise error("message_not_found", status.HTTP_404_NOT_FOUND)
    return message


def reported_image(db: Session, message_id: int) -> GameMessageImage:
    """The picture of a message someone reported: the administration sees it to judge the report,
    and only then (it never browses the chats)."""
    reported = db.scalar(select(func.count()).select_from(Report).where(
        Report.target_kind == "wall_message", Report.target_id == message_id))
    picture = messages_svc.image_of(db, message_id) if reported else None
    if picture is None or picture.data is None:
        raise error("image_not_found", status.HTTP_404_NOT_FOUND)
    return picture


def delete_image(db: Session, admin: User, message: GameMessage) -> None:
    """Erase the picture for good and hide its message (the open reports about it are resolved)."""
    messages_svc.erase_image(db, message.id)
    hide_message(db, admin, message)


def hide_message(db: Session, admin: User, message: GameMessage) -> None:
    """Nobody sees it any more, its author included (it shows as removed). The text is kept."""
    if message.hidden_at is None:
        message.hidden_at, message.hidden_by = utcnow(), admin.id
        game = db.get(Game, message.game_id)
        if game is not None:
            bump_activity(db, game)  # open walls refresh and lose it
    close_open_about(db, admin, "message_hidden", message_id=message.id)


def unhide_message(db: Session, message: GameMessage) -> None:
    if message.hidden_at is not None:
        message.hidden_at = message.hidden_by = None
        game = db.get(Game, message.game_id)
        if game is not None:
            bump_activity(db, game)


# ------------------------------------------------------------------ personal data


def forget(db: Session, user: User) -> None:
    """Account deletion: their reports stay (unsigned); what was said about them loses its text."""
    db.execute(update(Report).where(Report.reporter_id == user.id).values(reporter_id=None))
    db.execute(update(Report).where(Report.resolved_by == user.id).values(resolved_by=None))
    db.execute(update(Report).where(Report.target_user_id == user.id).values(target_user_id=None, excerpt=None))
    db.execute(update(GameMessage).where(GameMessage.hidden_by == user.id).values(hidden_by=None))


def export(db: Session, user: User) -> list[dict[str, Any]]:
    """The reports someone sent (what about and why; never who else was involved)."""
    return [
        {"kind": r.target_kind, "reason": r.reason, "details": r.details, "at": r.created_at.isoformat()}
        for r in db.scalars(select(Report).where(Report.reporter_id == user.id).order_by(Report.id))
    ]
