from __future__ import annotations

import hashlib
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import PushSubscription, User
from ..notifications.dispatcher import enqueue
from ..security import check_rate_limit, get_current_user, user_agent
from ..services.games import error
from ..settings import get_settings
from .background import dispatch_now

router = APIRouter(prefix="/push", tags=["push"])

# The server POSTs to subscription endpoints, so only accept the real push services
# (prevents using the app as an SSRF proxy).
ALLOWED_PUSH_HOSTS = (
    "fcm.googleapis.com",
    "updates.push.services.mozilla.com",
    "push.services.mozilla.com",
    "web.push.apple.com",
    ".push.apple.com",
    ".notify.windows.com",
)


def endpoint_allowed(endpoint: str) -> bool:
    parts = urlsplit(endpoint)
    if parts.scheme != "https" or not parts.hostname:
        return False
    host = parts.hostname.lower()
    return any(host == h or (h.startswith(".") and host.endswith(h)) for h in ALLOWED_PUSH_HOSTS)


class Keys(BaseModel):
    p256dh: str = Field(min_length=10, max_length=255)
    auth: str = Field(min_length=8, max_length=64)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2048)
    keys: Keys


class UnsubscribeIn(BaseModel):
    endpoint: str = Field(max_length=2048)


def _hash(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()


@router.get("/config")
def push_config():
    s = get_settings()
    return {"enabled": s.push_enabled, "public_key": s.vapid_public_key or None}


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
def subscribe(
    body: SubscriptionIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if not endpoint_allowed(body.endpoint):
        raise error("push_endpoint_not_allowed")
    h = _hash(body.endpoint)
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint_hash == h))
    if sub is None:
        count = len(db.scalars(select(PushSubscription.id).where(PushSubscription.user_id == user.id)).all())
        if count >= 10:
            raise error("too_many_devices")
        sub = PushSubscription(endpoint=body.endpoint, endpoint_hash=h, user_id=user.id)
        db.add(sub)
    sub.user_id = user.id  # a device that changed account belongs to the new one
    sub.p256dh = body.keys.p256dh
    sub.auth = body.keys.auth
    sub.user_agent = user_agent(request)
    sub.failures = 0
    db.commit()
    return {"ok": True}


@router.delete("/subscriptions", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(body: UnsubscribeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint_hash == _hash(body.endpoint)))
    if sub is not None and sub.user_id == user.id:
        db.delete(sub)
        db.commit()


@router.post("/test", status_code=status.HTTP_202_ACCEPTED)
def test_push(background: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_rate_limit(db, f"push:test:{user.id}", 5, 600)
    enqueue(db, user.id, "test", {}, f"test:{user.id}:{utcnow().isoformat()}")
    db.commit()
    background.add_task(dispatch_now)
    return {"ok": True}
