from __future__ import annotations

import json
import logging

from py_vapid import Vapid
from pywebpush import WebPushException, webpush

from .base import Delivery, DeliveryResult, Message, Recipient

log = logging.getLogger(__name__)


class WebPushNotifier:
    """Web Push (RFC 8030) with VAPID (RFC 8292) and payload encryption (RFC 8291)."""

    channel = "push"

    def __init__(self, private_key: str, subject: str, ttl_seconds: int = 86400) -> None:
        self._vapid = Vapid.from_string(private_key)
        self._subject = subject
        self._ttl = ttl_seconds

    def send(self, recipient: Recipient, message: Message) -> DeliveryResult:
        if not (recipient.endpoint and recipient.p256dh and recipient.auth):
            return DeliveryResult(Delivery.PERMANENT_FAILURE, "incomplete subscription")
        payload = {"title": message.title, "body": message.body, "url": message.url, "tag": message.tag}
        try:
            webpush(
                subscription_info={
                    "endpoint": recipient.endpoint,
                    "keys": {"p256dh": recipient.p256dh, "auth": recipient.auth},
                },
                data=json.dumps(payload),
                vapid_private_key=self._vapid,
                vapid_claims={"sub": self._subject},
                ttl=self._ttl,
                timeout=10,
            )
        except WebPushException as exc:
            code = exc.response.status_code if exc.response is not None else None
            if code in (404, 410):
                return DeliveryResult(Delivery.PERMANENT_FAILURE, f"subscription gone ({code})")
            if code in (400, 403, 413):
                return DeliveryResult(Delivery.PERMANENT_FAILURE, f"rejected ({code})")
            return DeliveryResult(Delivery.RETRY, f"push error {code}: {str(exc)[:200]}")
        except Exception as exc:  # network errors etc.
            log.warning("web push failed: %s", exc)
            return DeliveryResult(Delivery.RETRY, str(exc)[:200])
        return DeliveryResult(Delivery.OK)
