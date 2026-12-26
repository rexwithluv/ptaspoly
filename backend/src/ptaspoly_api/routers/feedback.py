"""The mailbox (v3): leave an idea or a complaint for the administration, and read its answer."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import check_rate_limit, get_current_user
from ..services import feedback as svc

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackIn(BaseModel):
    kind: Literal["idea", "complaint", "bug", "praise"]
    text: str = Field(min_length=1, max_length=svc.MAX_TEXT)
    told: bool = False  # «shared» was true and its notice was on the screen


@router.get("")
def my_messages(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """What you have sent, newest first, with its answer if it has one and how it goes."""
    return {"messages": svc.mine(db, user), "shared": svc.shared()}


@router.post("", status_code=status.HTTP_201_CREATED)
def send(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The administration gets a notice (at most one a day)."""
    check_rate_limit(db, f"feedback:{user.id}", svc.PER_DAY, 86400)
    db.commit()
    message = svc.create(db, user, body.kind, body.text, body.told)
    db.commit()
    return svc.serialize_mine(message)


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
def read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The answers are on the screen: the mark in the menu goes."""
    svc.mark_read(db, user)
    db.commit()


@router.delete("/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(message_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Only your own; the administration stops seeing it too."""
    svc.remove(db, user, message_id)
    db.commit()
