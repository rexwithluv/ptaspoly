"""Mentions in the game chat (#217): "@bea" in a message lets Bea know.

The text stays plain text; a mention is just an "@nick" of someone in the game, found again when
the message is shown (the app does the same with the same rule). Whoever is mentioned gets a
notification through the usual outbox, so their preferences, quiet hours, vacation mode and
«Jugar en automático» apply as for any other game notification.

- one notification per person and message, however many times they are mentioned in it;
- never to yourself, nor to someone who blocked you;
- at most ``MAX_NOTIFIED`` people per message, so a mention cannot be used to spam a table.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Game, GameMessage, GameParticipant, UserBlock
from ..notifications.dispatcher import enqueue
from .games import _note_payload, display_name

# "@nick" not glued to a word before it (so "ana@example.com" is not a mention) nor followed by
# more nick characters; the same rule as frontend/src/lib/mentions.ts
MENTION_RE = re.compile(r"(?<![\w@])@([A-Za-z0-9_]{3,20})(?![A-Za-z0-9_])")
MAX_NOTIFIED = 5


def mentioned_nicks(text: str) -> list[str]:
    """The @nicks in a text, lower case, in order and without repeats."""
    seen: dict[str, None] = {}
    for m in MENTION_RE.finditer(text):
        seen.setdefault(m.group(1).lower(), None)
    return list(seen)


def notify_mentions(db: Session, game: Game, author: GameParticipant, message: GameMessage) -> int:
    """Queue a «X te menciona en «partida»» for everyone mentioned in the message. Returns how many."""
    nicks = mentioned_nicks(message.text)
    if not nicks:
        return 0
    seats = {p.user.username: p for p in game.participants if p.user is not None and p.user.username}
    targets = [seats[n] for n in nicks if n in seats and seats[n].id != author.id][:MAX_NOTIFIED]
    if not targets or author.user_id is None:
        return 0
    blocked_me = set(db.scalars(select(UserBlock.blocker_id).where(
        UserBlock.blocked_id == author.user_id, UserBlock.blocker_id.in_([p.user_id for p in targets]))))
    sent = 0
    for p in targets:
        if p.user_id in blocked_me or p.user_id == author.user_id:
            continue
        note = enqueue(db, p.user_id, "chat_mention", _note_payload(game, from_name=display_name(author)),
                       f"chat_mention:{message.id}:{p.user_id}", game.id)
        sent += note is not None
    return sent
