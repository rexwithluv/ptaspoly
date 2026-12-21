"""Waiting list (#27), the public side: ask for access and confirm the address.

The answer is the same whether the address is new, already waiting or already has an account,
so nobody can find out who plays here.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..security import check_rate_limit, client_ip
from ..services import access
from ..services.games import error
from .background import dispatch_now

router = APIRouter(prefix="/access-requests", tags=["access"])


class AccessIn(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=40)
    locale: Literal["es", "gl"] = "es"
    adult: bool = False
    accept_privacy: bool = False
    # a field people never see: bots fill it in
    website: str = Field(default="", max_length=200)


class ConfirmIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def ask(body: AccessIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    check_rate_limit(db, f"access:ip:{client_ip(request)}", 5, 3600)
    if not body.adult:
        raise error("adult_required")
    if not body.accept_privacy:
        raise error("legal_not_accepted")
    email = body.email.strip().lower()
    check_rate_limit(db, f"access:email:{email}", 3, 86400)
    if not body.website.strip():
        access.ask(db, email, body.display_name.strip(), body.locale)
    db.commit()
    background.add_task(dispatch_now)
    return {"ok": True}


@router.post("/confirm")
def confirm(body: ConfirmIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    check_rate_limit(db, f"access-confirm:ip:{client_ip(request)}", 20, 3600)
    req = access.confirm(db, body.token)
    db.commit()
    if req is None:
        raise error("invalid_token")
    background.add_task(dispatch_now)
    return {"ok": True}
