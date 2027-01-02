from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Depends, Path, Request, Response, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ptaspoly_engine import Dice

from ..db import get_db, utcnow
from ..deps import get_dice
from ..models import COUNTS, PIECES, RUNNING, Game, GameParticipant, NotificationPreference, User, UserSession
from ..notifications.dispatcher import GAME_KINDS, preferences
from ..security import (
    check_rate_limit,
    clear_session_cookie,
    get_account_user,
    get_current_session,
    get_current_user,
    hash_password,
    log_security_event,
    must_verify,
    password_problem,
    renew_session,
    revoke_sessions,
    verify_password,
)
from ..services import achievements, feedback, inbox
from ..services import friends as friends_svc
from ..services import home as home_svc
from ..services import two_factor as tf
from ..services.accounts import (
    accept_legal,
    correct_address,
    delete_account,
    export_user_data,
    pending_legal,
    send_email_token,
)
from ..services.changelog import parse_version, unseen
from ..services.games import AWAY_TURN_MINUTES, error
from ..services.profiles import COVERS
from ..services.stats import all_numbers, player_stats
from ..settings import get_settings

router = APIRouter(prefix="/me", tags=["me"])

COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$")
# names that could pass for the people running the site, or for parts of the app
RESERVED_USERNAMES = {
    "admin", "administrador", "administradora", "administracion", "root", "soporte", "support", "ayuda", "axuda",
    "help", "staff", "equipo", "moderador", "moderadora", "sistema", "system", "banca", "banco", "bank", "casina",
    "ptaspoly", "oficial", "official", "info", "contacto", "noreply", "todas", "todos", "everyone", "anonimo",
}


def username_problem(name: str) -> str | None:
    if not USERNAME_RE.match(name):
        return "bad_username"
    if name in RESERVED_USERNAMES or name.startswith(("admin", "ptaspoly", "casina")):
        return "username_reserved"
    return None


def nick_base(text: str) -> str:
    """Letters, digits and _ only, lower case, without accents: "Ana María" -> "anamaria"."""
    import unicodedata

    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9_]", "", plain)[:16] or "xogo"
    return base if len(base) >= 3 else (base + "___")[:3]


def free_nicks(db: Session, base: str, how_many: int, extra: tuple[str, ...] = ()) -> list[str]:
    """Free, valid @nicks made from ``base``: the ``extra`` endings first, then base2, base3..."""
    taken = set(db.scalars(select(User.username).where(User.username.like(f"{base[:16]}%"))))
    found: list[str] = []
    for ending in [*extra, "", *range(2, 1000)]:
        candidate = f"{base[:16]}{ending}"[:20]
        if candidate not in taken and candidate not in found and username_problem(candidate) is None:
            found.append(candidate)
            if len(found) == how_many:
                break
    return found


def suggest_username(db: Session, user: User) -> str:
    """A free @nick made from the display name: "Ana María" -> "anamaria", "anamaria2"..."""
    free = free_nicks(db, nick_base(user.display_name), 1)
    return free[0] if free else f"{nick_base(user.display_name)[:12]}{user.id}"


def random_username(user: User) -> str:
    """For when many people with the same name arrive at once and the next number is always taken."""
    return f"{nick_base(user.display_name)[:14]}{100_000 + secrets.randbelow(900_000)}"


def username_taken(db: Session, name: str, user: User | None = None) -> bool:
    others = select(User.id).where(User.username == name)
    if user is not None:
        others = others.where(User.id != user.id)
    return db.scalar(others) is not None


def serialize_me(db: Session, user: User) -> dict:
    s = get_settings()
    return {
        "id": user.id,
        "email": user.email,
        "email_verified": user.email_verified_at is not None,
        # the day the days to confirm it are over (only while it is pending), and whether they are
        "verify_by": user.verify_by.isoformat() if user.verify_by and not user.email_verified_at else None,
        "must_verify": must_verify(user),
        "display_name": user.display_name,
        "piece": user.piece,
        "avatar_color": user.avatar_color,
        "locale": user.locale,
        "is_admin": user.is_admin,
        "legal_pending": pending_legal(db, user),
        "news": [v["version"] for v in unseen(user.last_seen_version)],
        "friend_requests": friends_svc.requests_waiting(db, user),
        "to_claim": achievements.to_claim(db, user),
        "feedback_replies": feedback.replies_waiting(db, user),
        **({"admin_waiting": inbox.all_waiting(db)} if user.is_admin else {}),
        "push_available": s.push_enabled,
        "email_available": s.email_enabled,
        "ui_prefs": {**DEFAULT_UI, **(user.ui_prefs or {}), "theme": known_skin((user.ui_prefs or {}).get("theme", "tradicional"))},
        "timezone": user.timezone,
        "quiet_start": user.quiet_start,
        "quiet_end": user.quiet_end,
        "away_until": user.away_until.isoformat() if user.away_until else None,
        "address": user.address,
        "pronouns": user.pronouns,
        "motto": user.motto,
        "cover": user.cover,
        "profile_hidden": user.profile_hidden or [],
        "frame": user.frame,
        "title": user.title,
        # marked by the administration as «De la casa», and whether their friends see it
        "house": user.house,
        "house_shown": not user.house_hidden,
        "username": user.username,
        "username_suggestion": None if user.username else suggest_username(db, user),
        "two_factor": user.totp_enabled_at is not None,
        "two_factor_available": tf.available(),
        "two_factor_required": tf.admin_needs_it(user),
    }


SKINS = ("tradicional", "casina", "burbuja", "rua")
# skins that no longer exist (#45, #215) and the one that takes their place, both when an app from
# before sends them and when they are stored (the first three were also converted in b81d2e4f6a93)
RETIRED_SKINS = {"ria": "casina", "minimal": "rua", "moderno": "rua", "duro": "tradicional"}


def known_skin(name: object) -> str:
    if name in SKINS:
        return str(name)
    return RETIRED_SKINS.get(str(name), "tradicional")


class UiPrefs(BaseModel):
    theme: Literal["tradicional", "casina", "burbuja", "rua"] = "tradicional"
    view: Literal["2d", "3d"] = "2d"
    sound: bool = True
    music: bool = False  # background music on the game screen, off by default
    music_volume: int = Field(default=45, ge=0, le=100)
    motion: Literal["full", "reduced"] = "full"
    dark: Literal["auto", "light", "dark"] = "auto"
    speed: Literal["normal", "slow", "step"] = "normal"  # "step": wait for a tap after each move
    auto_end: bool = False  # end the turn by itself when there is nothing left to decide
    shortcuts: bool = True  # play with the keyboard (#446): space, Enter, numbers and letters
    narrator: bool = False  # narrator mode (#57), off by default
    narrator_voice: bool = False  # read the narration aloud
    text: Literal["normal", "large", "xlarge"] = "normal"  # text size (#79)
    contrast: bool = False  # high contrast (#79)
    hide_adult: bool = False  # +18 boards out of «Nueva partida» and «Buscar partida» (#23)
    festive: bool = True  # dressed up on the holidays: snow in Nadal, confetti in Entroido…
    chat_order: Literal["old_first", "new_first"] = "old_first"  # newest at the bottom (as always) or on top
    chat_box: Literal["bar", "card"] = "bar"  # the box to write: a tray at the foot of the chat, or a card
    # your properties in a game (#184): the list, title deeds by group, cards with buttons, or a pile per group
    props_view: Literal["list", "deeds", "cards", "table"] = "list"
    idol: Literal["badgyal", "ariana", "gaga"] = "badgyal"  # who you prayed to last at the BoyBerry: the one chosen for you next time

    @field_validator("theme", mode="before")
    @classmethod
    def _retired_theme(cls, v: object) -> str:
        """An app still open from before #45 may send an old skin name: take the new one
        (anything else unknown is still rejected)."""
        return RETIRED_SKINS.get(v, v) if isinstance(v, str) else v


DEFAULT_UI = UiPrefs().model_dump()


class ProfileIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=40)
    piece: str | None = None
    avatar_color: str | None = None
    locale: Literal["es", "gl"] | None = None
    ui_prefs: UiPrefs | None = None
    timezone: str | None = Field(default=None, max_length=64)
    # quiet hours in minutes after local midnight; send both as null to disable
    quiet_start: int | None = Field(default=None, ge=0, le=1439)
    quiet_end: int | None = Field(default=None, ge=0, le=1439)
    away_until: datetime | None = None
    address: Literal["f", "m", "n"] | None = None
    pronouns: str | None = Field(default=None, max_length=20)  # "" clears them
    username: str | None = Field(default=None, max_length=20)
    motto: str | None = Field(default=None, max_length=80)  # "" clears it
    cover: str | None = Field(default=None, max_length=20)  # the four of everyone, or one that you have won
    frame: str | None = Field(default=None, max_length=20)  # prizes of the achievements; "" takes them off
    title: str | None = Field(default=None, max_length=20)
    showcase: list[str] | None = Field(default=None, max_length=achievements.SHOWCASE)  # [] leaves it to the app
    house_shown: bool | None = None  # only says something for who is «De la casa»
    profile_hidden: list[Literal["numbers", "games", "medals"]] | None = Field(default=None, max_length=8)


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)


class EmailChangeIn(BaseModel):
    current_password: str = Field(max_length=128)
    new_email: EmailStr


class PasswordConfirmIn(BaseModel):
    password: str = Field(max_length=128)


class PrefIn(BaseModel):
    channel: Literal["push", "email"]
    kind: str
    enabled: bool


class PrefsIn(BaseModel):
    preferences: list[PrefIn] = Field(max_length=50)


class LegalIn(BaseModel):
    documents: list[Literal["terms", "privacy"]] = Field(min_length=1)


@router.get("")
def get_me(user: User = Depends(get_account_user), db: Session = Depends(get_db)):
    return serialize_me(db, user)


@router.get("/stats")
def my_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Your own numbers (#78, #79): games, wins, rent collected, best street and on-time streak."""
    return player_stats(db, user, utcnow())


@router.get("/numbers")
def my_numbers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """All your numbers, by subject (v3)."""
    return {"name": user.display_name, "mine": True, "numbers": all_numbers(db, user, utcnow())}


@router.get("/profile")
def my_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Your own profile, whole, with what your friends do not see marked in `hidden`."""
    from ..services.profiles import profile

    return profile(db, user, user, utcnow())


@router.get("/plaza")
def my_plaza(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Home screen (v3): who is in the square, and the news of your games and your friends."""
    return home_svc.home(db, user, utcnow())


@router.get("/home", deprecated=True)
def my_home(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The home screen of v2: an app that is still open, or kept by the phone, asks here until it
    reloads. Its numbers as always, and a quiet day. To be removed in the version after v3.0."""
    return {"stats": player_stats(db, user, utcnow()), "highlights": [], "games": {}, "paper": False}


@router.get("/achievements")
def my_achievements(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """All of them, with how far you are, what waits to be claimed and the prizes you have."""
    return achievements.page(db, user)


class ClaimIn(BaseModel):
    keys: list[Annotated[str, Field(max_length=30)]] | None = Field(default=None, min_length=1, max_length=100)  # None: all


@router.post("/achievements/claim")
def claim(body: ClaimIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prizes = achievements.claim(db, user, body.keys)
    db.commit()
    return {"prizes": prizes, "page": achievements.page(db, user)}


class ReactionIn(BaseModel):
    kind: Literal["viva", "jaja", "pesame"] | None = None  # None takes yours off


@router.put("/news/{news_id}/reaction")
def react(news_id: Annotated[str, Path(pattern=r"^a?\d{1,18}$")], body: ReactionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, f"news:react:{user.id}", 60, 60)
    db.commit()
    out = home_svc.react(db, user, news_id, body.kind)
    db.commit()
    return out


@router.post("/news-seen")
def news_seen(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The player read (or dismissed) the "what's new" notice of the running version."""
    if parse_version(get_settings().version):
        user.last_seen_version = get_settings().version
        db.commit()
    return serialize_me(db, user)


@router.patch("")
def update_me(body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.display_name is not None:
        user.display_name = body.display_name.strip()
    if body.piece is not None:
        if body.piece not in PIECES:
            raise error("unknown_piece")
        user.piece = body.piece
    if body.avatar_color is not None:
        if not COLOR_RE.match(body.avatar_color):
            raise error("bad_color")
        user.avatar_color = body.avatar_color
    if body.locale is not None and body.locale != user.locale:
        user.locale = body.locale
        user.gl_since = utcnow() if body.locale == "gl" else None  # going back to Spanish starts the count again
    if body.ui_prefs is not None:
        # only what was sent, on top of what the account has now: another device may have changed the
        # rest meanwhile (#324). The row is locked, so two devices saving at once do not undo each other
        saved = db.scalar(select(User.ui_prefs).where(User.id == user.id).with_for_update())
        user.ui_prefs = {**(saved or {}), **body.ui_prefs.model_dump(exclude_unset=True)}
    if body.timezone is not None:
        if body.timezone not in available_timezones():
            raise error("bad_timezone")
        user.timezone = body.timezone
    fields = body.model_fields_set
    if "quiet_start" in fields or "quiet_end" in fields:
        if (body.quiet_start is None) != (body.quiet_end is None):
            raise error("bad_quiet_hours")
        user.quiet_start, user.quiet_end = body.quiet_start, body.quiet_end
    if "away_until" in fields:
        set_away(db, user, body.away_until)
    if body.address is not None:
        user.address = body.address
    if body.pronouns is not None:
        user.pronouns = body.pronouns.strip() or None
    if body.motto is not None:
        user.motto = " ".join(body.motto.split()) or None  # one line, however it was pasted
    if body.cover is not None:
        if body.cover in COVERS:
            user.cover = body.cover
        else:
            achievements.put_on(db, user, "cover", body.cover or COVERS[0])
    if body.frame is not None:
        achievements.put_on(db, user, "frame", body.frame)
    if body.title is not None:
        achievements.put_on(db, user, "title", body.title)
    if body.showcase is not None:
        achievements.set_showcase(db, user, body.showcase)
    if body.house_shown is not None:
        user.house_hidden = not body.house_shown
    if body.profile_hidden is not None:
        user.profile_hidden = sorted(set(body.profile_hidden))
    if body.username is not None:
        name = body.username.strip().lstrip("@").lower()
        if name != user.username:
            if problem := username_problem(name):
                raise error(problem)
            if username_taken(db, name, user):
                raise error("username_taken", status.HTTP_409_CONFLICT)
            user.username = name
            try:
                db.flush()
            except IntegrityError:  # someone else took it at this very moment
                raise error("username_taken", status.HTTP_409_CONFLICT) from None
    db.commit()
    return serialize_me(db, user)


def set_away(db: Session, user: User, until: datetime | None) -> None:
    """Vacation mode. While active, turns where it is your move get a short deadline."""
    now = utcnow()
    if until is not None:
        if until.tzinfo is not None:
            until = until.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
        if until <= now:
            until = None
        elif until > now + timedelta(days=60):
            raise error("away_too_long")
    user.away_until = until
    if until is None:
        return
    rows = db.scalars(
        select(Game).join(GameParticipant, GameParticipant.id == Game.current_participant_id)
        .where(RUNNING, COUNTS, GameParticipant.user_id == user.id)
    )
    for game in rows:
        deadline = now + timedelta(minutes=AWAY_TURN_MINUTES)
        if game.turn_deadline is None or game.turn_deadline > deadline:
            game.turn_deadline = deadline
        game.reminder_at = None


def _require_password(db: Session, request: Request, user: User, password: str) -> None:
    if not verify_password(user, password):
        log_security_event(db, request, "reauth_failed", user.id)
        db.commit()
        raise error("wrong_password", status.HTTP_403_FORBIDDEN)


# ------------------------------------------------------------------ two-step verification (#129)


class TwoFactorCodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class TwoFactorOffIn(BaseModel):
    password: str = Field(max_length=128)
    code: str = Field(min_length=6, max_length=20)


def _two_factor_available() -> None:
    if not tf.available():
        raise error("two_factor_unavailable", status.HTTP_503_SERVICE_UNAVAILABLE)


@router.get("/2fa")
def two_factor_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    on = user.totp_enabled_at is not None
    return {"available": tf.available(), "enabled": on, "recovery_left": tf.recovery_left(db, user) if on else 0}


@router.post("/2fa/setup")
def two_factor_setup(
    body: PasswordConfirmIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Step 1: with your password, a new secret to scan (not active until a code confirms it)."""
    _two_factor_available()
    if user.totp_enabled_at is not None:
        raise error("two_factor_already_on", status.HTTP_409_CONFLICT)
    check_rate_limit(db, f"2fa:{user.id}", 20, 3600)
    _require_password(db, request, user, body.password)
    secret, stored = tf.new_secret()
    user.totp_secret = stored
    db.commit()
    return {"secret": secret, "uri": tf.provisioning_uri(secret, user)}


@router.post("/2fa/enable")
def two_factor_enable(
    body: TwoFactorCodeIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Step 2: a code from the app proves it was scanned; the recovery codes are shown once."""
    _two_factor_available()
    if user.totp_enabled_at is not None:
        raise error("two_factor_already_on", status.HTTP_409_CONFLICT)
    check_rate_limit(db, f"2fa:{user.id}", 20, 3600)
    if not tf.check_code(user, body.code):
        db.commit()
        raise error("bad_code")
    user.totp_enabled_at = utcnow()
    codes = tf.new_recovery_codes(db, user)
    log_security_event(db, request, "two_factor_on", user.id)
    db.commit()
    return {"recovery_codes": codes}


@router.post("/2fa/recovery-codes")
def two_factor_new_codes(
    body: TwoFactorOffIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """New recovery codes (the old ones stop working): password and a code from the app."""
    _two_factor_available()
    check_rate_limit(db, f"2fa:{user.id}", 20, 3600)
    _require_password(db, request, user, body.password)
    if user.totp_enabled_at is None or not tf.check_code(user, body.code):
        db.commit()
        raise error("bad_code")
    codes = tf.new_recovery_codes(db, user)
    log_security_event(db, request, "two_factor_new_codes", user.id)
    db.commit()
    return {"recovery_codes": codes}


@router.post("/2fa/disable", status_code=status.HTTP_204_NO_CONTENT)
def two_factor_disable(
    body: TwoFactorOffIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Off: password and a code from the app (or a recovery code)."""
    check_rate_limit(db, f"2fa:{user.id}", 20, 3600)
    _require_password(db, request, user, body.password)
    if user.totp_enabled_at is None:
        return
    if not (tf.check_code(user, body.code) or tf.use_recovery_code(db, user, body.code)):
        db.commit()
        raise error("bad_code")
    tf.switch_off(db, user)
    log_security_event(db, request, "two_factor_off", user.id)
    db.commit()


@router.put("/password")
def change_password(
    body: PasswordIn,
    request: Request,
    response: Response,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    user = session.user
    _require_password(db, request, user, body.current_password)
    if problem := password_problem(body.new_password, user.email):
        raise error(problem)
    user.password_hash = hash_password(body.new_password)
    renew_session(db, user, request, response)
    log_security_event(db, request, "password_changed", user.id)
    db.commit()
    return {"ok": True}


@router.put("/email", status_code=status.HTTP_202_ACCEPTED)
def change_email(
    body: EmailChangeIn, request: Request, user: User = Depends(get_account_user), db: Session = Depends(get_db)
):
    _require_password(db, request, user, body.current_password)
    new_email = body.new_email.strip().lower()
    if db.scalar(select(User.id).where(User.email == new_email)):
        raise error("email_taken", status.HTTP_409_CONFLICT)
    check_rate_limit(db, f"change-email:{user.id}", 5, 3600)
    if user.email_verified_at is None:
        correct_address(db, user, new_email)
    else:
        send_email_token(db, user, "change_email", new_email)
    log_security_event(db, request, "email_change_requested", user.id)
    db.commit()
    return {"ok": True}


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
def resend_verification(user: User = Depends(get_account_user), db: Session = Depends(get_db)):
    if user.email_verified_at is None:
        check_rate_limit(db, f"resend:{user.id}", 3, 3600)
        send_email_token(db, user, "verify")
        db.commit()
    return {"ok": True}


@router.get("/sessions")
def list_sessions(session: UserSession = Depends(get_current_session), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(UserSession).where(UserSession.user_id == session.user_id).order_by(UserSession.last_used_at.desc())
    )
    return [
        {
            "id": s.id,
            "user_agent": s.user_agent,
            "ip_prefix": s.ip_prefix,
            "created_at": s.created_at.isoformat(),
            "last_used_at": s.last_used_at.isoformat(),
            "current": s.id == session.id,
        }
        for s in rows
    ]


@router.post("/sessions/close-others", status_code=status.HTTP_204_NO_CONTENT)
def revoke_other_sessions(request: Request, session: UserSession = Depends(get_current_session), db: Session = Depends(get_db)):
    """Sign out everywhere else (lost phone, shared computer); this device stays signed in."""
    revoke_sessions(db, session.user_id, keep_session_id=session.id)
    log_security_event(db, request, "sessions_revoked", session.user_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_session(
    session_id: int, request: Request, session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    target = db.get(UserSession, session_id)
    if target is None or target.user_id != session.user_id:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    db.delete(target)
    log_security_event(db, request, "session_revoked", session.user_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/notifications")
def get_notification_prefs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = preferences(db, user.id)
    return {
        "preferences": [
            {"channel": c, "kind": k, "enabled": prefs[(c, k)]} for c in ("push", "email") for k in GAME_KINDS
        ]
    }


@router.put("/notifications")
def set_notification_prefs(body: PrefsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for p in body.preferences:
        if p.kind not in GAME_KINDS:
            raise error("unknown_kind")
        row = db.get(NotificationPreference, (user.id, p.channel, p.kind))
        if row is None:
            db.add(NotificationPreference(user_id=user.id, channel=p.channel, kind=p.kind, enabled=p.enabled))
        else:
            row.enabled = p.enabled
    db.commit()
    return get_notification_prefs(user, db)


@router.post("/legal-acceptances")
def accept_documents(body: LegalIn, user: User = Depends(get_account_user), db: Session = Depends(get_db)):
    accept_legal(db, user, list(body.documents))
    db.commit()
    return serialize_me(db, user)


@router.get("/export")
def export_data(user: User = Depends(get_account_user), db: Session = Depends(get_db)):
    data = export_user_data(db, user)
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="ptaspoly-my-data.json"'},
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    body: PasswordConfirmIn,
    request: Request,
    user: User = Depends(get_account_user),
    db: Session = Depends(get_db),
    dice: Dice = Depends(get_dice),
):
    _require_password(db, request, user, body.password)
    delete_account(db, user, request, dice)
    db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response
