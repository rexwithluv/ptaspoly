"""Password hashing, sessions, rate limiting, CSRF and audit logging."""

from __future__ import annotations

import hashlib
import ipaddress
import secrets
from datetime import timedelta
from functools import lru_cache
from importlib import resources

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .db import get_db, utcnow
from .models import RateLimitHit, SecurityEvent, User, UserSession
from .settings import get_settings

# argon2id with the library defaults (RFC 9106 "low memory" profile: t=3, m=64 MiB, p=4)
_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("ptaspoly-dummy-password-for-timing")

MIN_PASSWORD = 10
MAX_PASSWORD = 128


# ---------------------------------------------------------------- passwords


@lru_cache
def _common_passwords() -> frozenset[str]:
    text = resources.files("ptaspoly_api").joinpath("data/common_passwords.txt").read_text("utf-8")
    return frozenset(line.strip().lower() for line in text.splitlines() if line.strip())


def password_problem(password: str, email: str | None = None) -> str | None:
    """Return an error code if the password is unacceptable, else None."""
    if len(password) < MIN_PASSWORD:
        return "password_too_short"
    if len(password) > MAX_PASSWORD:
        return "password_too_long"
    lowered = password.lower()
    if lowered in _common_passwords() or len(set(password)) < 4:
        return "password_too_common"
    if email and lowered == email.split("@")[0].lower():
        return "password_like_email"
    return None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(user: User | None, password: str) -> bool:
    """Constant-ish time: always runs one argon2 verification."""
    if user is None:
        try:
            _hasher.verify(_DUMMY_HASH, password)
        except VerificationError:
            pass
        return False
    try:
        _hasher.verify(user.password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
    if _hasher.check_needs_rehash(user.password_hash):
        user.password_hash = _hasher.hash(password)
    return True


# ---------------------------------------------------------------- tokens


def new_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_code(length: int = 10) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no ambiguous characters
    return "".join(secrets.choice(alphabet) for _ in range(length))


# ---------------------------------------------------------------- request info


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "0.0.0.0"  # noqa: S104


def ip_prefix(ip: str) -> str:
    """Truncate IPs before storing them (data minimisation): IPv4 /24, IPv6 /48."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return "unknown"
    prefix = 24 if addr.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False))


def user_agent(request: Request) -> str:
    return (request.headers.get("user-agent") or "")[:255]


def log_security_event(
    db: Session, request: Request | None, kind: str, user_id: int | None, detail: str | None = None
) -> None:
    db.add(
        SecurityEvent(
            user_id=user_id,
            kind=kind,
            detail=detail,
            ip_prefix=ip_prefix(client_ip(request)) if request else None,
            user_agent=user_agent(request) if request else None,
        )
    )


# ---------------------------------------------------------------- rate limiting


def check_rate_limit(db: Session, bucket: str, limit: int, window_seconds: int, count: bool = True) -> None:
    """Sliding-window limiter stored in the database (works across replicas). With ``count`` off it only
    looks: whoever calls it adds the hit when what it limits really happens."""
    now = utcnow()
    since = now - timedelta(seconds=window_seconds)
    hits = db.scalar(
        select(func.count()).select_from(RateLimitHit).where(
            RateLimitHit.bucket == bucket, RateLimitHit.created_at >= since
        )
    )
    if (hits or 0) >= limit:
        db.commit()
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail={"code": "rate_limited"})
    if count:
        db.add(RateLimitHit(bucket=bucket[:191], created_at=now))
        db.flush()


# ---------------------------------------------------------------- sessions


def create_session(db: Session, user: User, request: Request, response: Response) -> UserSession:
    settings = get_settings()
    token = new_token()
    now = utcnow()
    session = UserSession(
        user_id=user.id,
        token_hash=token_hash(token),
        created_at=now,
        last_used_at=now,
        expires_at=now + timedelta(days=settings.session_days),
        user_agent=user_agent(request),
        ip_prefix=ip_prefix(client_ip(request)),
    )
    db.add(session)
    set_session_cookie(response, token)
    return session


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie,
        token,
        max_age=settings.session_days * 86400,
        path=settings.api_prefix,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        settings.session_cookie,
        path=settings.api_prefix,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )


def revoke_sessions(db: Session, user_id: int, keep_session_id: int | None = None) -> None:
    stmt = delete(UserSession).where(UserSession.user_id == user_id)
    if keep_session_id is not None:
        stmt = stmt.where(UserSession.id != keep_session_id)
    db.execute(stmt)


def renew_session(db: Session, user: User, request: Request, response: Response) -> UserSession:
    """A new session here and none anywhere else. In this order: deleting first would lock the gap where
    the new one goes, and two people doing it at once would wait for each other (a deadlock)."""
    session = create_session(db, user, request, response)
    db.flush()
    revoke_sessions(db, user.id, keep_session_id=session.id)
    return session


def _load_session(request: Request, db: Session) -> UserSession | None:
    token = request.cookies.get(get_settings().session_cookie)
    if not token or len(token) > 200:
        return None
    session = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash(token)))
    if session is None or session.user.disabled_at is not None:
        return None
    now = utcnow()
    if session.expires_at <= now:
        db.delete(session)
        db.commit()
        return None
    # sliding expiration, written at most once an hour
    if now - session.last_used_at > timedelta(hours=1):
        session.last_used_at = now
        session.expires_at = now + timedelta(days=get_settings().session_days)
        session.user.last_seen_at = now
        db.commit()
    return session


def get_current_session(request: Request, db: Session = Depends(get_db)) -> UserSession:
    session = _load_session(request, db)
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail={"code": "not_authenticated"})
    request.state.session = session
    return session


def must_verify(user: User) -> bool:
    """The days to confirm the address are over (v3). Without e-mail on the server nobody could, and an
    administrator is never left out: they have to be able to open the panel if the e-mails fail."""
    return (user.email_verified_at is None and user.verify_by is not None and user.verify_by <= utcnow()
            and not user.is_admin and get_settings().email_enabled)


def get_account_user(session: UserSession = Depends(get_current_session)) -> User:
    """Whoever signed in, even with the address overdue: only for what they need to put it right."""
    return session.user


def get_current_user(user: User = Depends(get_account_user)) -> User:
    if must_verify(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "email_unconfirmed"})
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    session = _load_session(request, db)
    return session.user if session else None


# ---------------------------------------------------------------- CSRF

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "ptaspoly"


def csrf_problem(request: Request) -> str | None:
    """Reject cross-site state-changing requests.

    The session cookie is SameSite=Strict already; on top of that we require a custom
    header (which cross-site forms cannot set without a CORS preflight that we never
    allow) and, when the browser sends it, an Origin that belongs to this app.
    """
    if request.method not in UNSAFE_METHODS:
        return None
    if request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        return "csrf_header_missing"
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in get_settings().allowed_origins:
        return "csrf_bad_origin"
    if request.headers.get("sec-fetch-site") == "cross-site":
        return "csrf_cross_site"
    return None
