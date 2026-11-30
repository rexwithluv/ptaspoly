"""Admin panel (issue #33): look after the platform without touching the database by hand.

Only for accounts with ``is_admin``. Minimal, respectful metrics (counts, no tracking). Every
action is written to ``security_events``. No reports or moderation queue for now.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import Game, GameParticipant, Invitation, Notification, SecurityEvent, User
from ..security import get_current_user, log_security_event, revoke_sessions
from ..services.games import error
from ..settings import get_settings
from .invitations import serialize_invitation

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise error("forbidden", status.HTTP_403_FORBIDDEN)
    return user


def _count(db: Session, stmt) -> int:
    return int(db.scalar(stmt) or 0)


@router.get("/overview")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    now = utcnow()
    week, day = now - timedelta(days=7), now - timedelta(days=1)
    try:
        migration = db.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:  # noqa: BLE001 - a fresh test database has no alembic table
        db.rollback()
        migration = None
    games = dict(db.execute(select(Game.status, func.count()).group_by(Game.status)).all())
    return {
        "version": get_settings().version,
        "migration": migration,
        "users": {
            "total": _count(db, select(func.count()).select_from(User)),
            "verified": _count(db, select(func.count()).select_from(User).where(User.email_verified_at.is_not(None))),
            "active_7d": _count(db, select(func.count()).select_from(User).where(User.last_seen_at >= week)),
            "new_7d": _count(db, select(func.count()).select_from(User).where(User.created_at >= week)),
            "disabled": _count(db, select(func.count()).select_from(User).where(User.disabled_at.is_not(None))),
        },
        "games": {k: int(games.get(k, 0)) for k in ("lobby", "active", "finished", "abandoned")},
        # the worker plays expired turns and sends notifications: if these pile up, it is not running
        "worker": {
            "overdue_turns": _count(db, select(func.count()).select_from(Game).where(
                Game.status == "active", Game.turn_deadline < now - timedelta(minutes=10))),
            "stuck_notifications": _count(db, select(func.count()).select_from(Notification).where(
                Notification.status == "pending", Notification.next_attempt_at < now - timedelta(minutes=10))),
            "last_notification_sent_at": (lambda d: d.isoformat() if d else None)(
                db.scalar(select(func.max(Notification.sent_at)))),
        },
        "last_24h": {
            "failed_notifications": _count(db, select(func.count()).select_from(Notification).where(
                Notification.status == "failed", Notification.created_at >= day)),
            "failed_logins": _count(db, select(func.count()).select_from(SecurityEvent).where(
                SecurityEvent.kind == "login_failed", SecurityEvent.created_at >= day)),
        },
    }


@router.get("/users")
def users(q: str = Query(default="", max_length=100), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.created_at.desc()).limit(100)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.display_name.ilike(like), User.email.ilike(like)))
    rows = db.scalars(stmt).all()
    seats = dict(db.execute(
        select(GameParticipant.user_id, func.count()).where(GameParticipant.user_id.in_([u.id for u in rows]))
        .group_by(GameParticipant.user_id)
    ).all()) if rows else {}
    return [
        {
            "id": u.id, "display_name": u.display_name, "email": u.email, "is_admin": u.is_admin,
            "verified": u.email_verified_at is not None, "disabled": u.disabled_at is not None,
            "created_at": u.created_at.isoformat(), "last_seen_at": u.last_seen_at.isoformat() if u.last_seen_at else None,
            "games": int(seats.get(u.id, 0)),
        }
        for u in rows
    ]


def _target(db: Session, admin: User, user_id: int) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    if target.id == admin.id or target.is_admin:
        raise error("cannot_disable_admin")
    return target


@router.post("/users/{user_id}/disable", status_code=status.HTTP_204_NO_CONTENT)
def disable(user_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Extreme cases only: the account cannot sign in and every session is closed. Its games go on
    (its turns play themselves when they time out)."""
    target = _target(db, admin, user_id)
    target.disabled_at = utcnow()
    revoke_sessions(db, target.id)
    log_security_event(db, request, "admin_disabled_user", target.id)
    db.commit()


@router.post("/users/{user_id}/enable", status_code=status.HTTP_204_NO_CONTENT)
def enable(user_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    target = _target(db, admin, user_id)
    target.disabled_at = None
    log_security_event(db, request, "admin_enabled_user", target.id)
    db.commit()


@router.get("/invitations")
def invitations(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Invitation).order_by(Invitation.created_at.desc(), Invitation.id.desc()).limit(50)).all()
    names = dict(db.execute(select(User.id, User.display_name).where(
        User.id.in_([i.created_by for i in rows if i.created_by]))).all()) if rows else {}
    return [{**serialize_invitation(i, db), "created_by": names.get(i.created_by), "created_at": i.created_at.isoformat()}
            for i in rows]
