"""The mailbox (v3): anyone signed in leaves an idea, a complaint, something broken or something they like.

Only the administration reads it, with the name of who wrote it. It can be answered once (they get
a notice and read it in their mailbox) or archived (nobody is told). What is about a person or a
chat message goes through a report instead (services/reports.py). With a private repository
connected, its text also goes there, unsigned (services/mailbox_issues.py).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import status
from sqlalchemy import delete, func, insert, literal, or_, select, update
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import FEEDBACK_STATUSES, Feedback, FeedbackIssueGone, User
from ..notifications.dispatcher import enqueue, tell_admins
from ..settings import get_settings
from .games import error

MAX_TEXT = 1000  # of the message and of the answer
PER_DAY = 10  # messages one person can send in a day
PAGE = 50


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def _clean(text: str) -> str:
    text = text.strip()
    if not text:
        raise error("message_empty")
    return text


def open_count(db: Session) -> int:
    return int(db.scalar(select(func.count()).select_from(Feedback).where(Feedback.status == "open")) or 0)


# ------------------------------------------------------------------ whoever writes


def mine(db: Session, me: User) -> list[dict[str, Any]]:
    rows = db.scalars(select(Feedback).where(Feedback.user_id == me.id).order_by(Feedback.id.desc()))
    return [serialize_mine(m) for m in rows]


def serialize_mine(m: Feedback) -> dict[str, Any]:
    """What its writer sees: never who answered, nor that it was archived."""
    return {"id": m.id, "kind": m.kind, "text": m.text, "at": _iso(m.created_at), "reply": m.reply,
            "replied_at": _iso(m.closed_at) if m.reply else None,
            "unread": bool((m.reply or m.done_told_at) and m.read_at is None),
            "progress": m.progress, "done_in": m.done_in if m.progress == "done" else None}


def shared() -> bool:
    """Is a private repository connected? Then whoever writes is told, and their text goes there too."""
    return bool(get_settings().mailbox_repo)


def create(db: Session, me: User, kind: str, text: str, told: bool = False) -> Feedback:
    """``told``: the notice about GitHub was on their screen. An app opened before it existed does not send it."""
    message = Feedback(user_id=me.id, kind=kind, text=_clean(text), status="open", app_version=get_settings().version[:40],
                       shared=told and shared())
    db.add(message)
    db.flush()
    tell_admins(db, "feedback", open_count(db))
    return message


def replies_waiting(db: Session, me: User) -> int:
    """Answers, and things already done, not read yet (the mark in the menu)."""
    return int(db.scalar(select(func.count()).select_from(Feedback).where(*_news(me))) or 0)


def _news(me: User) -> tuple:
    return (Feedback.user_id == me.id, Feedback.read_at.is_(None),
            or_(Feedback.reply.is_not(None), Feedback.done_told_at.is_not(None)))


def mark_read(db: Session, me: User) -> None:
    db.execute(update(Feedback).where(*_news(me)).values(read_at=utcnow()))


def remove(db: Session, me: User, message_id: int) -> None:
    if not drop(db, Feedback.id == message_id, Feedback.user_id == me.id):
        raise error("not_found", status.HTTP_404_NOT_FOUND)


def drop(db: Session, *which) -> int:
    """The only way to delete messages: their issues, if they have one, are noted to be deleted too."""
    db.scalars(select(Feedback.id).where(*which).with_for_update()).all()  # the worker is not sending them meanwhile
    now = utcnow()
    db.execute(insert(FeedbackIssueGone).from_select(
        ["feedback_id", "issue_number", "written_at", "next_try_at", "tries"],
        select(Feedback.id, Feedback.issue_number, Feedback.created_at, literal(now), literal(0)).where(
            *which, or_(Feedback.issue_number.is_not(None), Feedback.issue_tried_at.is_not(None)))))
    return int(db.execute(delete(Feedback).where(*which)).rowcount or 0)


# ------------------------------------------------------------------ administration


def serialize(db: Session, m: Feedback) -> dict[str, Any]:
    author, admin = db.get(User, m.user_id), db.get(User, m.closed_by) if m.closed_by else None
    return {
        "id": m.id, "kind": m.kind, "text": m.text, "status": m.status, "at": _iso(m.created_at), "app_version": m.app_version,
        "from": {"id": author.id, "name": author.display_name, "username": author.username},
        "reply": m.reply,
        "replied_at": _iso(m.closed_at) if m.reply else None,
        "replied_by": admin.display_name if m.reply and admin else None,
        "progress": m.progress, "done_in": m.done_in, "draft": None if m.reply else m.draft, "issue": _issue(m),
    }


def _issue(m: Feedback) -> dict[str, Any] | None:
    repo = get_settings().mailbox_repo
    return {"number": m.issue_number, "url": f"https://github.com/{repo}/issues/{m.issue_number}"} if repo and m.issue_number else None


def listing(db: Session, which: str, offset: int) -> dict[str, Any]:
    """One page of messages with that status (open: oldest first; the rest: newest first)."""
    counts = dict(db.execute(select(Feedback.status, func.count()).group_by(Feedback.status)).all())
    stmt = select(Feedback)
    if which != "all":
        stmt = stmt.where(Feedback.status == which)
    stmt = stmt.order_by(Feedback.id.asc() if which == "open" else Feedback.id.desc())
    rows = db.scalars(stmt.offset(offset).limit(PAGE + 1)).all()
    return {
        "counts": {s: int(counts.get(s, 0)) for s in FEEDBACK_STATUSES},
        "messages": [serialize(db, m) for m in rows[:PAGE]],
        "more": len(rows) > PAGE,
    }


def _locked(db: Session, message_id: int) -> Feedback:
    message = db.scalar(select(Feedback).where(Feedback.id == message_id).with_for_update())
    if message is None:  # its writer may have deleted it meanwhile
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    return message


def _close(message: Feedback, admin: User, new_status: str) -> None:
    message.status, message.closed_by, message.closed_at = new_status, admin.id, utcnow()


def answer(db: Session, admin: User, message_id: int, text: str) -> Feedback:
    """Once per message, also when it was archived. Whoever wrote it gets a notice."""
    text, message = _clean(text), _locked(db, message_id)
    if message.reply is not None:
        raise error("feedback_answered", status.HTTP_409_CONFLICT)
    message.reply, message.read_at = text, None
    _close(message, admin, "answered")
    enqueue(db, message.user_id, "feedback_reply", {}, f"feedback_reply:{message.id}")
    return message


def archive(db: Session, admin: User, message_id: int) -> Feedback:
    message = _locked(db, message_id)
    if message.status == "answered":
        raise error("feedback_answered", status.HTTP_409_CONFLICT)
    if message.status == "open":
        _close(message, admin, "archived")
    return message


# ------------------------------------------------------------------ personal data


def forget(db: Session, user: User) -> None:
    """Account deletion: what they wrote goes with it; the answers they gave stay, unsigned."""
    drop(db, Feedback.user_id == user.id)
    db.execute(update(Feedback).where(Feedback.closed_by == user.id).values(closed_by=None))


def export(db: Session, user: User) -> list[dict[str, Any]]:
    return [{"kind": m["kind"], "text": m["text"], "at": m["at"], "reply": m["reply"], "replied_at": m["replied_at"],
             "progress": m["progress"], "done_in": m["done_in"]}
            for m in mine(db, user)]
