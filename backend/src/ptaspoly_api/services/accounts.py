"""Account-level operations: e-mail tokens, legal acceptances, GDPR export and erasure."""

from __future__ import annotations

import base64
from datetime import timedelta
from functools import lru_cache
from typing import Any
from urllib.parse import quote

import yaml
from fastapi import Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ptaspoly_engine import Dice

from ..db import utcnow
from ..models import (
    AccessRequest,
    EmailToken,
    GameEvent,
    GameMessage,
    GameMessageImage,
    GameParticipant,
    Invitation,
    LegalAcceptance,
    LobbyRemoval,
    Notification,
    NotificationPreference,
    PushSubscription,
    SecurityEvent,
    TradeOfferRow,
    User,
    UserSession,
)
from ..notifications.dispatcher import enqueue
from ..security import log_security_event, new_token, token_hash
from ..settings import get_settings
from . import achievements as achievements_svc
from . import feedback as feedback_svc
from . import friends as friends_svc
from . import home as home_svc
from . import reports as reports_svc
from .games import resign_everywhere

TOKEN_LIFETIMES = {
    "verify": timedelta(days=7),
    "change_email": timedelta(hours=48),
    "reset": timedelta(hours=1),
    "login_2fa": timedelta(minutes=5),  # between the password and the code (#129); never e-mailed
}
TOKEN_NOTIFICATION = {"verify": "verify_email", "change_email": "change_email", "reset": "password_reset"}
TOKEN_PAGES = {"verify": "verify", "change_email": "verify", "reset": "reset"}


@lru_cache
def legal_versions() -> dict[str, int]:
    path = get_settings().config_dir / "legal" / "versions.yaml"
    with path.open(encoding="utf-8") as fh:
        return {k: int(v) for k, v in yaml.safe_load(fh).items()}


def pending_legal(db: Session, user: User) -> list[str]:
    accepted = {
        (a.document, a.version)
        for a in db.scalars(select(LegalAcceptance).where(LegalAcceptance.user_id == user.id))
    }
    return [doc for doc, version in legal_versions().items() if (doc, version) not in accepted]


def accept_legal(db: Session, user: User, documents: list[str] | None = None) -> None:
    versions = legal_versions()
    for doc in documents or list(versions):
        if doc in versions:
            db.add(LegalAcceptance(user_id=user.id, document=doc, version=versions[doc]))


def send_email_token(db: Session, user: User, purpose: str, address: str | None = None,
                     next_page: str | None = None) -> None:
    token = new_token()
    now = utcnow()
    db.add(
        EmailToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=token_hash(token),
            new_email=address if purpose == "change_email" else None,
            created_at=now,
            expires_at=now + TOKEN_LIFETIMES[purpose],
        )
    )
    link = f"{get_settings().public_url}/{TOKEN_PAGES[purpose]}?token={token}"
    if next_page:
        link += f"&next={quote(next_page, safe='')}"
    enqueue(
        db,
        user.id,
        TOKEN_NOTIFICATION[purpose],
        {"link": link, "email": address or user.email},
        f"{purpose}:{token_hash(token)}",
    )


def confirm_address(db: Session, user: User) -> None:
    """The address is theirs: no more hurry, and their place in the waiting list, if any, goes."""
    user.email_verified_at = utcnow()
    user.verify_by = None
    db.execute(delete(AccessRequest).where(
        AccessRequest.email == user.email, AccessRequest.status.in_(("unconfirmed", "pending"))))


def correct_address(db: Session, user: User, address: str) -> None:
    """An address never confirmed (a typo, as a rule) is replaced at once, and the links sent to the
    old one stop working: whoever reads that inbox has nothing to do with this account."""
    db.execute(delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose != "login_2fa"))
    user.email = address
    send_email_token(db, user, "verify")


def consume_token(db: Session, token: str, purposes: tuple[str, ...]) -> EmailToken | None:
    row = db.scalar(select(EmailToken).where(EmailToken.token_hash == token_hash(token)).with_for_update())
    if row is None or row.purpose not in purposes or row.used_at or row.expires_at < utcnow():
        return None
    row.used_at = utcnow()
    return row


def _exported_image(img: GameMessageImage | None) -> dict[str, Any]:
    """A picture you sent in a chat (#253), in the export as a data URL you can open in a browser."""
    if img is None:
        return {}
    if img.data is None:  # expired with its game (retention)
        return {"image_expired_at": img.expired_at.isoformat() if img.expired_at else None}
    return {"image": f"data:{img.content_type};base64,{base64.b64encode(img.data).decode()}"}


def export_user_data(db: Session, user: User) -> dict[str, Any]:
    def iso(dt):
        return dt.isoformat() if dt else None

    participations = db.scalars(select(GameParticipant).where(GameParticipant.user_id == user.id)).all()
    games = []
    for p in participations:
        messages = db.scalars(select(GameMessage).where(GameMessage.participant_id == p.id)
                              .order_by(GameMessage.id)).all()
        pictures = {img.message_id: img for img in db.scalars(select(GameMessageImage).where(
            GameMessageImage.message_id.in_([m.id for m in messages])))} if messages else {}
        events = db.scalars(
            select(GameEvent).where(GameEvent.game_id == p.game_id, GameEvent.participant_id == p.id)
            .order_by(GameEvent.seq)
        ).all()
        games.append(
            {
                "game": p.game.name,
                "game_id": p.game.public_id,
                "status": p.game.status,
                "piece": p.piece,
                "joined_at": iso(p.joined_at),
                "my_events": [{"seq": e.seq, "kind": e.kind, "data": e.payload, "at": iso(e.created_at)}
                              for e in events],
                "my_wall_messages": [
                    {"text": m.text, "at": iso(m.created_at), "deleted_at": iso(m.deleted_at),
                     "hidden_at": iso(m.hidden_at), **_exported_image(pictures.get(m.id))}
                    for m in messages
                ],
                "my_trade_offers": [
                    {"offer": o.payload, "note": o.note, "status": o.status, "at": iso(o.created_at)}
                    for o in db.scalars(select(TradeOfferRow).where(TradeOfferRow.from_participant_id == p.id)
                                        .order_by(TradeOfferRow.id))
                ],
            }
        )
    return {
        "exported_at": iso(utcnow()),
        "profile": {
            "email": user.email,
            "email_verified_at": iso(user.email_verified_at),
            "display_name": user.display_name,
            "username": user.username,
            "form_of_address": {"f": "feminine", "m": "masculine", "n": "neutral"}.get(user.address, user.address),
            "pronouns": user.pronouns,
            "motto": user.motto,
            "cover": user.cover,
            "frame": user.frame,
            "title": user.title,
            "showcase": user.showcase or [],
            "hidden_from_friends": user.profile_hidden or [],
            "piece": user.piece,
            "avatar_color": user.avatar_color,
            "locale": user.locale,
            "in_galician_since": iso(user.gl_since),
            "of_the_house": {"marked": user.house, "hidden": user.house_hidden},
            "created_at": iso(user.created_at),
            "last_seen_at": iso(user.last_seen_at),
            "last_reminded_at": iso(user.nudged_at),
            "interface_preferences": user.ui_prefs or {},
            "timezone": user.timezone,
            "quiet_hours": {"start_minute": user.quiet_start, "end_minute": user.quiet_end},
            "away_until": iso(user.away_until),
        },
        "legal_acceptances": [
            {"document": a.document, "version": a.version, "accepted_at": iso(a.accepted_at)}
            for a in db.scalars(select(LegalAcceptance).where(LegalAcceptance.user_id == user.id))
        ],
        "notification_preferences": [
            {"channel": n.channel, "kind": n.kind, "enabled": n.enabled}
            for n in db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
        ],
        "push_subscriptions": [
            {"user_agent": s.user_agent, "created_at": iso(s.created_at)}
            for s in db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id))
        ],
        "sessions": [
            {"user_agent": s.user_agent, "ip_prefix": s.ip_prefix, "created_at": iso(s.created_at),
             "last_used_at": iso(s.last_used_at)}
            for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id))
        ],
        "security_events": [
            {"kind": e.kind, "ip_prefix": e.ip_prefix, "at": iso(e.created_at)}
            for e in db.scalars(select(SecurityEvent).where(SecurityEvent.user_id == user.id))
        ],
        "invitations_created": [
            {"code": i.code, "uses": i.uses, "max_uses": i.max_uses, "created_at": iso(i.created_at)}
            for i in db.scalars(select(Invitation).where(Invitation.created_by == user.id))
        ],
        "games": games,
        "friends": friends_svc.export(db, user),
        "achievements": achievements_svc.export(db, user),
        "news_reactions": home_svc.export(db, user),
        "reports_sent": reports_svc.export(db, user),
        "feedback": feedback_svc.export(db, user),
    }


def delete_account(db: Session, user: User, request: Request, dice: Dice) -> None:
    """Right to erasure: resign from games, anonymise seats, delete personal data."""
    resign_everywhere(db, user, dice)
    # wall messages are personal data: erase their text (the seat itself stays, anonymised)
    seats = select(GameParticipant.id).where(GameParticipant.user_id == user.id)
    db.execute(
        GameMessage.__table__.update().where(GameMessage.participant_id.in_(seats))
        .values(text="", deleted_at=utcnow())
    )
    # and their pictures (#253)
    db.execute(delete(GameMessageImage).where(GameMessageImage.message_id.in_(
        select(GameMessage.id).where(GameMessage.participant_id.in_(seats)))))
    # the notes they wrote on their trade offers, and their place in the waiting list, with the address
    db.execute(TradeOfferRow.__table__.update().where(TradeOfferRow.from_participant_id.in_(seats)).values(note=None))
    db.execute(delete(AccessRequest).where(AccessRequest.email == user.email))
    db.execute(
        GameParticipant.__table__.update().where(GameParticipant.user_id == user.id).values(user_id=None)
    )
    for model in (UserSession, PushSubscription, NotificationPreference, EmailToken, Notification,
                  LegalAcceptance, LobbyRemoval):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(SecurityEvent.__table__.delete().where(SecurityEvent.user_id == user.id))
    friends_svc.forget(db, user)
    home_svc.forget(db, user)
    achievements_svc.forget(db, user)
    reports_svc.forget(db, user)
    feedback_svc.forget(db, user)
    log_security_event(db, request, "account_deleted", None)
    db.delete(user)
