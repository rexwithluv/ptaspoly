from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import PIECES, Game, Invitation, InvitationUse, User, UserSession
from ..security import (
    check_rate_limit,
    clear_session_cookie,
    client_ip,
    create_session,
    get_current_session,
    hash_password,
    log_security_event,
    password_problem,
    revoke_sessions,
    verify_password,
)
from ..services.accounts import accept_legal, consume_token, send_email_token
from ..services.changelog import parse_version
from ..services.games import error
from ..settings import get_settings
from .me import serialize_me, suggest_username, username_problem

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterIn(BaseModel):
    code: str = Field(min_length=4, max_length=32)
    email: EmailStr
    password: str = Field(max_length=128)
    display_name: str = Field(min_length=1, max_length=40)
    locale: Literal["es", "gl"] = "es"
    piece: str | None = None
    accept_legal: bool
    # how texts about and for you are worded (#74); optional pronouns and @nick (one is made up if empty)
    address: Literal["f", "m", "n"] = "n"
    pronouns: str | None = Field(default=None, max_length=20)
    username: str | None = Field(default=None, max_length=20)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(max_length=128)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def valid_invitation(db: Session, code: str, lock: bool = False) -> Invitation | None:
    stmt = select(Invitation).where(Invitation.code == code.strip().upper())
    if lock:
        stmt = stmt.with_for_update()
    inv = db.scalar(stmt)
    if inv is None or inv.expires_at < utcnow() or inv.uses >= inv.max_uses:
        return None
    return inv


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate_limit(db, f"register:ip:{client_ip(request)}", 10, 3600)
    if not body.accept_legal:
        raise error("legal_not_accepted")
    inv = valid_invitation(db, body.code, lock=True)
    if inv is None:
        db.commit()
        raise error("invalid_invitation")
    email = _normalize_email(body.email)
    if problem := password_problem(body.password, email):
        db.commit()
        raise error(problem)
    if db.scalar(select(User.id).where(User.email == email)):
        db.commit()
        raise error("email_taken", status.HTTP_409_CONFLICT)
    username = (body.username or "").strip().lstrip("@").lower() or None
    if username is not None:
        if problem := username_problem(username):
            db.commit()
            raise error(problem)
        if db.scalar(select(User.id).where(User.username == username)):
            db.commit()
            raise error("username_taken", status.HTTP_409_CONFLICT)
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        display_name=body.display_name.strip(),
        locale=body.locale,
        piece=body.piece if body.piece in PIECES else "octopus",
        is_admin=inv.grants_admin,
        address=body.address,
        pronouns=(body.pronouns or "").strip() or None,
        username=username,
        # a new account has nothing "new" to be told about
        last_seen_version=get_settings().version if parse_version(get_settings().version) else None,
    )
    db.add(user)
    db.flush()
    if user.username is None:
        user.username = suggest_username(db, user)
    inv.uses += 1
    db.add(InvitationUse(invitation_id=inv.id, user_id=user.id))
    accept_legal(db, user)
    send_email_token(db, user, "verify")
    create_session(db, user, request, response)
    log_security_event(db, request, "registered", user.id)
    game_id = None
    if inv.game_id:
        game = db.get(Game, inv.game_id)
        game_id = game.public_id if game else None
    db.commit()
    return {"user": serialize_me(db, user), "game_id": game_id}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    limit = get_settings().login_rate_limit
    email = _normalize_email(body.email)
    check_rate_limit(db, f"login:ip:{client_ip(request)}", limit * 3, 900)
    check_rate_limit(db, f"login:email:{email}", limit, 900)
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(user, body.password) or (user is not None and user.disabled_at is not None):
        log_security_event(db, request, "login_failed", user.id if user else None)
        db.commit()
        raise error("invalid_credentials", status.HTTP_401_UNAUTHORIZED)
    assert user is not None
    create_session(db, user, request, response)
    user.last_seen_at = utcnow()
    log_security_event(db, request, "login", user.id)
    db.commit()
    return {"user": serialize_me(db, user)}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    db.delete(db.merge(session))
    db.commit()
    clear_session_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/verify-email")
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(db, f"verify:ip:{client_ip(request)}", 30, 3600)
    row = consume_token(db, body.token, ("verify", "change_email"))
    if row is None:
        db.commit()
        raise error("invalid_token")
    user = db.get(User, row.user_id)
    assert user is not None
    if row.purpose == "change_email" and row.new_email:
        if db.scalar(select(User.id).where(User.email == row.new_email, User.id != user.id)):
            db.commit()
            raise error("email_taken", status.HTTP_409_CONFLICT)
        user.email = row.new_email
        log_security_event(db, request, "email_changed", user.id)
    user.email_verified_at = utcnow()
    db.commit()
    return {"ok": True}


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    email = _normalize_email(body.email)
    check_rate_limit(db, f"forgot:ip:{client_ip(request)}", 10, 3600)
    check_rate_limit(db, f"forgot:email:{email}", 3, 3600)
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        send_email_token(db, user, "reset")
        log_security_event(db, request, "password_reset_requested", user.id)
    db.commit()
    # same answer whether or not the address exists
    return {"ok": True}


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate_limit(db, f"reset:ip:{client_ip(request)}", 20, 3600)
    row = consume_token(db, body.token, ("reset",))
    if row is None:
        db.commit()
        raise error("invalid_token")
    user = db.get(User, row.user_id)
    assert user is not None
    if problem := password_problem(body.password, user.email):
        db.rollback()
        raise error(problem)
    user.password_hash = hash_password(body.password)
    user.email_verified_at = user.email_verified_at or utcnow()  # they proved access to the inbox
    revoke_sessions(db, user.id)
    create_session(db, user, request, response)
    log_security_event(db, request, "password_reset", user.id)
    db.commit()
    return {"user": serialize_me(db, user)}
