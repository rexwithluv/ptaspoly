"""Waiting list (#27): ask for access, confirm the address, an admin lets you in.

Requests belong to people without an account, so their e-mails do not go through the
notification outbox (which needs a user): the request row says which e-mail is due and the
worker sends it here, with retries, like the outbox does.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import utcnow
from ..i18n import t
from ..models import AccessRequest, Invitation, User
from ..notifications.base import Delivery, Message, Notifier, Recipient
from ..notifications.dispatcher import enqueue
from ..notifications.mail import compose
from ..security import new_code, new_token, token_hash
from ..settings import Settings, get_settings

log = logging.getLogger(__name__)

CONFIRM_LIFETIME = timedelta(days=7)
INVITATION_LIFETIME = timedelta(days=14)
MAX_MAIL_ATTEMPTS = 6


def pending_count(db: Session) -> int:
    return int(db.scalar(select(func.count()).select_from(AccessRequest).where(AccessRequest.status == "pending")) or 0)


def ask(db: Session, email: str, display_name: str, locale: str) -> None:
    """Record (or refresh) a request and queue the confirmation e-mail. Says nothing about whether
    the address already has an account or a request: the caller answers the same either way."""
    if db.scalar(select(User.id).where(User.email == email)):
        return
    req = db.scalar(select(AccessRequest).where(AccessRequest.email == email).with_for_update())
    if req is not None and req.status != "unconfirmed":
        return  # already waiting, let in or declined: nothing new to send
    token = new_token()
    now = utcnow()
    if req is None:
        req = AccessRequest(email=email, display_name=display_name, locale=locale, status="unconfirmed",
                            created_at=now, mail_attempts=0)
        db.add(req)
    req.display_name, req.locale, req.created_at = display_name, locale, now
    req.token_hash = token_hash(token)
    _queue_mail(req, "confirm", f"{get_settings().public_url}/join/confirm?token={token}")


def confirm(db: Session, token: str) -> AccessRequest | None:
    req = db.scalar(select(AccessRequest).where(AccessRequest.token_hash == token_hash(token)).with_for_update())
    if req is None or req.status != "unconfirmed" or req.created_at < utcnow() - CONFIRM_LIFETIME:
        return None
    now = utcnow()
    req.status, req.confirmed_at, req.token_hash = "pending", now, None
    req.mail = req.mail_link = None  # the confirmation e-mail did its job
    db.flush()
    _tell_admins(db, now)
    return req


def _tell_admins(db: Session, now) -> None:
    """At most one notice a day per admin: «there are N requests waiting»."""
    n = pending_count(db)
    admins = db.scalars(select(User.id).where(User.is_admin.is_(True), User.disabled_at.is_(None))).all()
    for admin_id in admins:
        enqueue(db, admin_id, "access_requests", {"n": n}, f"access_requests:{admin_id}:{now.date().isoformat()}")


def approve(db: Session, req: AccessRequest, admin: User) -> Invitation:
    now = utcnow()
    inv = Invitation(code=new_code(), created_by=admin.id, max_uses=1, grants_admin=False,
                     expires_at=now + INVITATION_LIFETIME, created_at=now)
    db.add(inv)
    db.flush()
    req.status, req.decided_at, req.decided_by, req.invitation_id = "approved", now, admin.id, inv.id
    _queue_mail(req, "approved", f"{get_settings().public_url}/invite/{inv.code}")
    return inv


def decline(req: AccessRequest, admin: User) -> None:
    req.status, req.decided_at, req.decided_by = "declined", utcnow(), admin.id
    req.mail = req.mail_link = None  # declining is silent


def _queue_mail(req: AccessRequest, which: str, link: str) -> None:
    req.mail, req.mail_link, req.mail_attempts, req.mail_next_at = which, link, 0, utcnow()


def build_message(req: AccessRequest, settings: Settings) -> Message:
    loc, app, link = req.locale, settings.app_name, req.mail_link or settings.public_url
    key = f"access_{req.mail}"
    subject = t(loc, f"{key}.subject", app=app)
    body = t(loc, f"{key}.body", app=app)
    return Message(title=subject, body=body, url=link, subject=subject,
                   mail=compose(settings, loc, req.display_name, t(loc, f"{key}.title", app=app), body,
                                t(loc, f"{key}.button"), link, note=t(loc, f"{key}.note", days=INVITATION_LIFETIME.days)))


def send_mails(db: Session, notifier: Notifier | None, settings: Settings | None = None, limit: int = 20) -> int:
    """Send the due waiting-list e-mails. Without e-mail configured they simply wait. Commits."""
    if notifier is None:
        return 0
    s = settings or get_settings()
    now = utcnow()
    rows = list(db.scalars(
        select(AccessRequest).where(AccessRequest.mail.is_not(None), AccessRequest.mail_next_at <= now)
        .order_by(AccessRequest.id).limit(limit).with_for_update(skip_locked=True)
    ))
    sent = 0
    for req in rows:
        req.mail_attempts += 1
        result = notifier.send(Recipient(0, req.display_name, req.locale, email=req.email), build_message(req, s))
        if result.status == Delivery.OK:
            req.mail = req.mail_link = None
            sent += 1
        elif result.status == Delivery.RETRY and req.mail_attempts < MAX_MAIL_ATTEMPTS:
            req.mail_next_at = utcnow() + timedelta(seconds=30 * 2 ** (req.mail_attempts - 1))
        else:
            log.warning("waiting list e-mail %s for request %s given up: %s", req.mail, req.id, result.error)
            req.mail = req.mail_link = None
    db.commit()
    return sent


def serialize(req: AccessRequest, invitation: Invitation | None = None) -> dict:
    def iso(d):
        return d.isoformat() if d else None

    return {
        "id": req.id, "email": req.email, "display_name": req.display_name, "locale": req.locale,
        "status": req.status, "created_at": iso(req.created_at), "confirmed_at": iso(req.confirmed_at),
        "decided_at": iso(req.decided_at),
        "registered": bool(invitation and invitation.uses > 0),
        "mail_pending": req.mail is not None,
    }
