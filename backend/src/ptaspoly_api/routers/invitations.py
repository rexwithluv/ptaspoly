from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import Game, Invitation, User
from ..security import check_rate_limit, client_ip, get_current_user, get_optional_user, new_code
from ..services import two_factor as tf
from ..services.games import error, participant_of
from ..services.tone import game_tone
from ..settings import get_settings
from .auth import valid_invitation

router = APIRouter(prefix="/invitations", tags=["invitations"])


class InvitationIn(BaseModel):
    max_uses: int = Field(default=1, ge=1, le=50)
    expires_days: int = Field(default=7, ge=1, le=30)
    game_id: str | None = None


def serialize_invitation(inv: Invitation, db: Session) -> dict:
    game = db.get(Game, inv.game_id) if inv.game_id else None
    return {
        "code": inv.code,
        "link": f"{get_settings().public_url}/invite/{inv.code}",
        "max_uses": inv.max_uses,
        "uses": inv.uses,
        "expires_at": inv.expires_at.isoformat(),
        "game": {"id": game.public_id, "name": game.name} if game else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_invitation(body: InvitationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not tf.acts_as_admin(user) and body.max_uses > 10:
        raise error("too_many_uses")
    check_rate_limit(db, f"invite:create:{user.id}", 20, 86400)
    game_id = None
    if body.game_id:
        game = db.scalar(select(Game).where(Game.public_id == body.game_id))
        if game is None or participant_of(game, user) is None:
            raise error("game_not_found", status.HTTP_404_NOT_FOUND)
        game_id = game.id
    inv = Invitation(
        code=new_code(),
        created_by=user.id,
        game_id=game_id,
        max_uses=body.max_uses,
        expires_at=utcnow() + timedelta(days=body.expires_days),
    )
    db.add(inv)
    db.commit()
    return serialize_invitation(inv, db)


@router.get("")
def my_invitations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Invitation).where(Invitation.created_by == user.id).order_by(Invitation.created_at.desc()).limit(50)
    )
    return [serialize_invitation(i, db) for i in rows]


@router.get("/{code}")
def check_invitation(code: str, request: Request, user: User | None = Depends(get_optional_user),
                     db: Session = Depends(get_db)):
    """Public: lets the sign-up page say who invited you. Rate limited against guessing.
    Only somebody signed in is told which room it is, to go straight there."""
    check_rate_limit(db, f"invite:check:{client_ip(request)}", 30, 600)
    inv = valid_invitation(db, code)
    db.commit()
    if inv is None:
        raise error("invalid_invitation", status.HTTP_404_NOT_FOUND)
    inviter = db.get(User, inv.created_by) if inv.created_by else None
    game = db.get(Game, inv.game_id) if inv.game_id else None
    return {
        "valid": True,
        "invited_by": inviter.display_name if inviter else None,
        "game_name": game.name if game else None,
        "game_tone": game_tone(game) if game else None,
        "game_id": game.public_id if game and user else None,
    }
