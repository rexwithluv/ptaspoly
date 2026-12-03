"""Other people's public identity (#111): for now, whether an @nick is free while you type it."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import check_rate_limit, client_ip, get_optional_user
from .me import free_nicks, nick_base, username_problem

router = APIRouter(prefix="/users", tags=["users"])

# endings to try first when the @nick is taken: "ana" -> "ana_gz", "ana_xogo", then "ana2"...
SUGGESTED_ENDINGS = ("_gz", "_xoga", "_xogo")


@router.get("/nick-available")
def nick_available(
    request: Request,
    nick: str = Query(min_length=1, max_length=40),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Is this @nick free? Also used while registering, so no session is needed; the limit stops
    it from being a way to list everyone's @nick."""
    if user is not None:
        check_rate_limit(db, f"nick:user:{user.id}", 60, 60)
    else:
        check_rate_limit(db, f"nick:ip:{client_ip(request)}", 20, 60)
    name = nick.strip().lstrip("@").lower()
    problem = username_problem(name)
    if problem == "bad_username":
        status, suggestions = "bad_format", []
    elif user is not None and name == user.username:
        status, suggestions = "yours", []
    else:
        owner = db.scalar(select(User.id).where(User.username == name)) if problem is None else None
        status = "reserved" if problem else ("taken" if owner else "free")
        suggestions = [] if status == "free" else free_nicks(db, nick_base(name), 3, SUGGESTED_ENDINGS)
    db.commit()  # keep the rate-limit hit
    return {"nick": name, "status": status, "suggestions": suggestions}
