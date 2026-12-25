"""Who can create an account, and how long an address can stay unconfirmed (v3).

Anybody can sign up, unless the administration closes the door; then it is an invitation or the
waiting list (services.access). A new account plays at once and has a few days to confirm its
address: after that the API answers nothing but what is needed to confirm it (security.get_current_user).
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import ServerSetting, User
from ..settings import get_settings

VERIFY_MARGIN = timedelta(days=3)
OPEN = "registration_open"


def is_open(db: Session) -> bool:
    row = db.get(ServerSetting, OPEN)
    return True if row is None else bool(row.value)


def set_open(db: Session, value: bool) -> None:
    row = db.get(ServerSetting, OPEN)
    if row is None:
        db.add(ServerSetting(name=OPEN, value=value))
    else:
        row.value, row.updated_at = value, utcnow()


def created_today(db: Session) -> int:
    since = utcnow() - timedelta(days=1)
    return int(db.scalar(select(func.count()).select_from(User).where(User.created_at >= since)) or 0)


def full_today(db: Session) -> bool:
    """A flood of new accounts: the door closes by itself until tomorrow. Invitations still work."""
    return created_today(db) >= get_settings().open_registrations_per_day


def serialize(db: Session) -> dict:
    return {"open": is_open(db), "today": created_today(db), "per_day": get_settings().open_registrations_per_day}
