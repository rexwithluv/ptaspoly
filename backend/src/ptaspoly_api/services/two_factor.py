"""Two-step verification with an authenticator app (TOTP) and recovery codes (#129).

Off unless PTASPOLY_TOTP_KEY holds a Fernet key: the TOTP secrets are stored encrypted with it,
so a copy of the database alone does not let anyone generate codes. Recovery codes are stored as
sha256, like every other token, and each works once.
"""

from __future__ import annotations

import secrets

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import RecoveryCode, User
from ..security import token_hash
from ..settings import get_settings

RECOVERY_CODES = 10
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: read from paper


def available() -> bool:
    return bool(get_settings().totp_key)


def admin_needs_it(user: User) -> bool:
    """An administrator without two-step verification while it is available: no admin powers yet."""
    return user.is_admin and available() and user.totp_enabled_at is None


def acts_as_admin(user: User) -> bool:
    return user.is_admin and not admin_needs_it(user)


def _fernet() -> Fernet:
    return Fernet(get_settings().totp_key.encode())


def new_secret() -> tuple[str, str]:
    """A fresh secret: (as shown to the person, as stored)."""
    secret = pyotp.random_base32()
    return secret, _fernet().encrypt(secret.encode()).decode()


def _secret(user: User) -> str | None:
    if not user.totp_secret:
        return None
    try:
        return _fernet().decrypt(user.totp_secret.encode()).decode()
    except InvalidToken:  # the key changed: treat it as not set up
        return None


def provisioning_uri(secret: str, user: User) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=get_settings().app_name)


def check_code(user: User, code: str) -> bool:
    """A 6-digit code from the app, allowing one step of clock drift either way."""
    secret = _secret(user)
    code = code.replace(" ", "")
    return bool(secret) and code.isdigit() and len(code) == 6 and pyotp.TOTP(secret).verify(code, valid_window=1)


def new_recovery_codes(db: Session, user: User) -> list[str]:
    """Replace the recovery codes; returns them in clear, the only time they are seen."""
    # only if there are any: deleting none locks the gap where the new ones go, and two people
    # turning it on at once would wait for each other (a deadlock)
    if db.scalar(select(RecoveryCode.id).where(RecoveryCode.user_id == user.id).limit(1)):
        db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
    codes = []
    for _ in range(RECOVERY_CODES):
        raw = "".join(secrets.choice(ALPHABET) for _ in range(8))
        code = f"{raw[:4]}-{raw[4:]}"
        codes.append(code)
        db.add(RecoveryCode(user_id=user.id, code_hash=token_hash(code)))
    return codes


def use_recovery_code(db: Session, user: User, code: str) -> bool:
    normalized = code.strip().lower().replace(" ", "")
    if len(normalized) == 8:
        normalized = f"{normalized[:4]}-{normalized[4:]}"
    row = db.scalar(select(RecoveryCode).where(
        RecoveryCode.user_id == user.id, RecoveryCode.code_hash == token_hash(normalized), RecoveryCode.used_at.is_(None)))
    if row is None:
        return False
    row.used_at = utcnow()
    return True


def recovery_left(db: Session, user: User) -> int:
    return len(db.scalars(select(RecoveryCode.id).where(
        RecoveryCode.user_id == user.id, RecoveryCode.used_at.is_(None))).all())


def switch_off(db: Session, user: User) -> None:
    user.totp_secret = None
    user.totp_enabled_at = None
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user.id))
