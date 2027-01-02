from __future__ import annotations

import random
import time
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import PIECES, EmailToken, Game, Invitation, InvitationUse, RateLimitHit, User, UserSession
from ..security import (
    check_rate_limit,
    clear_session_cookie,
    client_ip,
    create_session,
    get_current_session,
    hash_password,
    log_security_event,
    new_token,
    password_problem,
    renew_session,
    revoke_sessions,
    token_hash,
    verify_password,
)
from ..services import signup
from ..services import two_factor as tf
from ..services.accounts import (
    TOKEN_LIFETIMES,
    accept_legal,
    confirm_address,
    consume_token,
    send_email_token,
)
from ..services.changelog import parse_version
from ..services.games import error
from ..settings import get_settings
from .me import random_username, serialize_me, suggest_username, username_problem, username_taken

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterIn(BaseModel):
    # without a code only while the registration is open (v3, services.signup)
    code: str | None = Field(default=None, min_length=4, max_length=32)
    email: EmailStr
    password: str = Field(max_length=128)
    display_name: str = Field(min_length=1, max_length=40)
    locale: Literal["es", "gl"] = "es"
    piece: str | None = None
    accept_legal: bool
    adult: bool = False  # 18 or older (#27): required since the platform is open to the public
    # how texts about and for you are worded (#74); optional pronouns and @nick (one is made up if empty)
    address: Literal["f", "m", "n"] = "n"
    pronouns: str | None = Field(default=None, max_length=20)
    username: str | None = Field(default=None, max_length=20)
    # a field people never see: bots fill it in
    website: str = Field(default="", max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ForgotIn(BaseModel):
    email: EmailStr
    # where they were going (a room, somebody's friend link): the link of the e-mail takes them there
    next: str | None = Field(default=None, max_length=300, pattern=r"^/[\w\-.][\w\-./?=&%]*$")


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


REGISTER_TRIES = 8
OPEN_PER_IP = 10  # accounts created without an invitation from one connection in a day


def _email_taken(db: Session, email: str) -> bool:
    return db.scalar(select(User.id).where(User.email == email)) is not None


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    check_rate_limit(db, f"register:ip:{client_ip(request)}", 10, 3600)
    if not body.accept_legal:
        raise error("legal_not_accepted")
    if not body.adult:
        raise error("adult_required")
    if body.website.strip():
        db.commit()
        raise error("signup_failed")
    if body.code is None:
        # the ones that worked from this connection today: a house or a residence can still be many
        check_rate_limit(db, f"register-open:ip:{client_ip(request)}", OPEN_PER_IP, 86400, count=False)
        if not signup.is_open(db):
            db.commit()
            raise error("registration_closed", status.HTTP_403_FORBIDDEN)
        if signup.full_today(db):
            db.commit()
            raise error("registration_full", status.HTTP_403_FORBIDDEN)
    db.commit()  # the attempt counts, whatever happens next
    password_hash = hash_password(body.password)
    # Two people may register at the same moment with the same name or email, and both see it free
    # (#312). The database stops the second one: undo everything and look again, now with the other
    # account in sight. It ends in the next free @nick, or in the usual «taken» answer.
    for attempt in range(REGISTER_TRIES):
        try:
            return _register(body, password_hash, request, response, db, crowded=attempt > 2)
        except (IntegrityError, OperationalError):
            db.rollback()
            if attempt == REGISTER_TRIES - 1:
                raise
            time.sleep(random.uniform(0, 0.05 * (attempt + 1)))
    raise AssertionError("unreachable")


def _register(body: RegisterIn, password_hash: str, request: Request, response: Response, db: Session,
              crowded: bool) -> dict:
    inv = valid_invitation(db, body.code, lock=True) if body.code is not None else None
    if inv is None and body.code is not None:
        db.commit()
        raise error("invalid_invitation")
    email = _normalize_email(body.email)
    if problem := password_problem(body.password, email):
        db.commit()
        raise error(problem)
    if _email_taken(db, email):
        db.commit()
        raise error("email_taken", status.HTTP_409_CONFLICT)
    username = (body.username or "").strip().lstrip("@").lower() or None
    if username is not None:
        if problem := username_problem(username):
            db.commit()
            raise error(problem)
        if username_taken(db, username):
            db.commit()
            raise error("username_taken", status.HTTP_409_CONFLICT)
    user = User(
        email=email,
        password_hash=password_hash,
        display_name=body.display_name.strip(),
        locale=body.locale,
        gl_since=utcnow() if body.locale == "gl" else None,
        piece=body.piece if body.piece in PIECES else "octopus",
        is_admin=inv is not None and inv.grants_admin,
        verify_by=utcnow() + signup.VERIFY_MARGIN if get_settings().email_enabled else None,
        address=body.address,
        pronouns=(body.pronouns or "").strip() or None,
        username=username,
        last_seen_at=utcnow(),
        # a new account has nothing "new" to be told about
        last_seen_version=get_settings().version if parse_version(get_settings().version) else None,
    )
    db.add(user)
    db.flush()
    if user.username is None:
        user.username = random_username(user) if crowded else suggest_username(db, user)
        db.flush()  # before the session cookie: from here on nothing clashes
    if inv is not None:
        inv.uses += 1
        db.add(InvitationUse(invitation_id=inv.id, user_id=user.id))
    else:
        db.add(RateLimitHit(bucket=f"register-open:ip:{client_ip(request)}", created_at=utcnow()))
    accept_legal(db, user)
    send_email_token(db, user, "verify")
    create_session(db, user, request, response)
    log_security_event(db, request, "registered", user.id)
    game_id = None
    if inv is not None and inv.game_id:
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
    if user.totp_enabled_at is not None and tf.available():
        # two-step verification (#129): no session yet, a short-lived ticket for the code
        ticket, now = new_token(), utcnow()
        db.add(EmailToken(user_id=user.id, purpose="login_2fa", token_hash=token_hash(ticket),
                          created_at=now, expires_at=now + TOKEN_LIFETIMES["login_2fa"]))
        db.commit()
        return {"two_factor": True, "ticket": ticket}
    create_session(db, user, request, response)
    user.last_seen_at = utcnow()
    log_security_event(db, request, "login", user.id)
    db.commit()
    return {"user": serialize_me(db, user)}


class LoginCodeIn(BaseModel):
    ticket: str = Field(max_length=100)
    code: str = Field(min_length=6, max_length=20)


@router.post("/login/2fa")
def login_second_step(body: LoginCodeIn, request: Request, response: Response, db: Session = Depends(get_db)):
    """The code from the app (or a recovery code) after the password: then the session."""
    limit = get_settings().login_rate_limit
    check_rate_limit(db, f"login2fa:ip:{client_ip(request)}", limit * 3, 900)
    row = db.scalar(select(EmailToken).where(EmailToken.token_hash == token_hash(body.ticket)).with_for_update())
    if row is None or row.purpose != "login_2fa" or row.used_at or row.expires_at < utcnow():
        db.commit()
        raise error("login_expired", status.HTTP_401_UNAUTHORIZED)
    user = db.get(User, row.user_id)
    assert user is not None
    check_rate_limit(db, f"login2fa:user:{user.id}", limit, 900)
    recovery = False
    ok = tf.check_code(user, body.code)
    if not ok and tf.use_recovery_code(db, user, body.code):
        ok = recovery = True
    if not ok or user.disabled_at is not None:
        log_security_event(db, request, "two_factor_failed", user.id)
        db.commit()
        raise error("bad_code", status.HTTP_401_UNAUTHORIZED)
    row.used_at = utcnow()
    create_session(db, user, request, response)
    user.last_seen_at = utcnow()
    log_security_event(db, request, "login", user.id)
    if recovery:
        log_security_event(db, request, "two_factor_recovery_used", user.id)
    db.commit()
    return {"user": serialize_me(db, user), "recovery_left": tf.recovery_left(db, user)}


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
    confirm_address(db, user)
    db.commit()
    return {"ok": True}


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    email = _normalize_email(body.email)
    check_rate_limit(db, f"forgot:ip:{client_ip(request)}", 10, 3600)
    check_rate_limit(db, f"forgot:email:{email}", 3, 3600)
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        send_email_token(db, user, "reset", next_page=body.next)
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
    if user.email_verified_at is None:
        confirm_address(db, user)  # they proved access to the inbox
    log_security_event(db, request, "password_reset", user.id)
    if user.totp_enabled_at is not None and tf.available():
        # the inbox alone does not get past two-step verification: they sign in, with the code
        revoke_sessions(db, user.id)
        db.commit()
        return {"two_factor": True}
    renew_session(db, user, request, response)
    db.commit()
    return {"user": serialize_me(db, user)}
