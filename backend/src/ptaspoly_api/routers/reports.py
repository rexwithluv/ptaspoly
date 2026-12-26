"""Reports (#130): tell the administration about a wall message or a person you have met."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import check_rate_limit, get_current_user
from ..services import reports as svc
from .background import dispatch_now

router = APIRouter(prefix="/reports", tags=["reports"])


class ReportIn(BaseModel):
    kind: Literal["wall_message", "user"]
    id: int = Field(ge=1)
    reason: Literal["spam", "insultos", "acoso", "contenido_sexual", "otro"]
    details: str | None = Field(default=None, max_length=svc.MAX_DETAILS)


@router.post("", status_code=status.HTTP_201_CREATED)
def report(body: ReportIn, background: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Only what you can read: a message of a game you can see, or someone you have met. The
    reported person is not told; the administration gets a notice."""
    check_rate_limit(db, f"report:{user.id}", svc.PER_DAY, 86400)
    db.commit()
    r = svc.create(db, user, body.kind, body.id, body.reason, body.details)
    db.commit()
    background.add_task(dispatch_now)
    return {"id": r.id}
