"""What waits for the administration: access requests (#27), reports (#130) and the mailbox."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AccessRequest, Feedback, Report

# the same names as the notices (``ADMIN_KINDS``)
_WAITING = {
    "access_requests": AccessRequest.status == "pending",
    "reports": Report.status == "open",
    "feedback": Feedback.status == "open",
}


def waiting(db: Session, kind: str) -> int:
    return int(db.scalar(select(func.count()).where(_WAITING[kind])) or 0)


def all_waiting(db: Session) -> int:
    """The number next to «Administración» in the menu."""
    return sum(waiting(db, kind) for kind in _WAITING)
