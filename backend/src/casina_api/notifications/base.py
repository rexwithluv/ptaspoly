"""Notification channel abstraction.

Every channel implements :class:`Notifier`. The dispatcher decides which channels to
try for each outbox entry; channels only know how to deliver one message.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class Delivery(StrEnum):
    OK = "ok"
    RETRY = "retry"  # transient problem, try again later
    PERMANENT_FAILURE = "permanent_failure"  # e.g. push subscription expired


@dataclass
class DeliveryResult:
    status: Delivery
    error: str | None = None


@dataclass
class Message:
    title: str
    body: str
    url: str
    tag: str | None = None
    # e-mail only
    subject: str | None = None
    email_text: str | None = None
    extra: dict = field(default_factory=dict)


@dataclass
class Recipient:
    user_id: int
    display_name: str
    locale: str
    email: str | None = None
    # web push only
    endpoint: str | None = None
    p256dh: str | None = None
    auth: str | None = None


class Notifier(Protocol):
    channel: str

    def send(self, recipient: Recipient, message: Message) -> DeliveryResult: ...
