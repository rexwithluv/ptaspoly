"""Transactional outbox: enqueue inside the business transaction, deliver later.

Routing rules for game notifications:

1. Try web push on every subscription of the user (if the user enabled push for that kind).
2. If no subscription accepted it (none registered, or all expired), fall back to e-mail
   when the user enabled e-mail for that kind and the address is verified.
3. Transient failures are retried with exponential backoff, up to MAX_ATTEMPTS.

Account e-mails (verify address, password reset, change address) always go by e-mail.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from ..db import utcnow
from ..i18n import t
from ..models import Game, GameParticipant, Notification, NotificationPreference, PushSubscription, User
from ..services import inbox
from ..settings import Settings, get_settings
from .base import Delivery, Message, Notifier, Recipient
from .email import EmailNotifier
from .mail import compose
from .webpush import WebPushNotifier

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 6
GAME_KINDS = (
    "your_turn", "turn_reminder", "game_started", "game_finished",
    "trade_offer", "trade_result", "auction_opened", "auction_won", "game_invite",
    *("friend_request", "friend_accepted", "friend_invite"),  # friends (#26)
    "chat_mention",  # someone wrote your @nick in the game chat (#217)
    "new_version",  # the app has new functions (#339): once per version
    "feedback_reply",  # the administration answered what you left in the mailbox
    *("game_paused", "game_resumed"),  # on hold until somebody comes back (services/pause.py)
    *("come_back", "autopilot_reminder"),  # the game is still here (services/comeback.py)
)
# the only news from a game you left to the bank
STILL_ON_AUTOPILOT = ("game_finished", "autopilot_reminder", "game_paused", "game_resumed")
FRIEND_KINDS = ("friend_request", "friend_accepted")  # they open the Friends screen, not a game
ACCOUNT_KINDS = ("verify_email", "password_reset", "change_email")
# for the administration: «there are N requests waiting» (#27), «N reports waiting» (#130) and the mailbox,
# by push and also by e-mail; the value is the tab of the panel they open
ADMIN_KINDS = {"access_requests": "requests", "reports": "reports", "feedback": "feedback"}
TELL_TRIES = 5
ADMIN_EVERY = timedelta(minutes=15)  # what arrives sooner than this after a notice goes together in the next one
ALL_KINDS = (*GAME_KINDS, "test", *ACCOUNT_KINDS, *ADMIN_KINDS)
# e-mail is only a fallback when push is unavailable; frequent kinds default to off
EMAIL_OFF_BY_DEFAULT = {"auction_opened", "trade_result", "chat_mention", "new_version", "game_resumed"}
DEFAULT_PREFS = {("push", k): True for k in GAME_KINDS} | {
    ("email", k): k not in EMAIL_OFF_BY_DEFAULT for k in GAME_KINDS
}


def quiet_until(user: User, now_utc: datetime) -> datetime | None:
    """If ``now`` falls in the user's quiet hours, the naive-UTC moment they end; else None."""
    if user.quiet_start is None or user.quiet_end is None or user.quiet_start == user.quiet_end:
        return None
    try:
        tz = ZoneInfo(user.timezone or "Europe/Madrid")
    except Exception:  # unknown zone
        tz = ZoneInfo("Europe/Madrid")
    local = now_utc.replace(tzinfo=ZoneInfo("UTC")).astimezone(tz)
    minute = local.hour * 60 + local.minute
    start, end = user.quiet_start, user.quiet_end
    inside = start <= minute < end if start < end else (minute >= start or minute < end)
    if not inside:
        return None
    end_local = local.replace(hour=end // 60, minute=end % 60, second=0, microsecond=0)
    if end_local <= local:
        end_local += timedelta(days=1)
    return end_local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def is_watching(db: Session, game_id: int, user_id: int, now: datetime) -> bool:
    until = db.scalar(
        select(GameParticipant.watching_until).where(
            GameParticipant.game_id == game_id, GameParticipant.user_id == user_id
        )
    )
    return bool(until and until > now)


def enqueue(
    db: Session,
    user_id: int,
    kind: str,
    payload: dict,
    dedup_key: str,
    game_id: int | None = None,
) -> Notification | None:
    """Add a notification to the outbox in the caller's transaction (deduplicated).

    Nothing about a game where the bank plays for you («Jugar en automático»): no «your turn»,
    no auctions, no trades. Only its end, so you find out how it went, and now and then that the bank
    is still at it. And nothing at all about a
    practice game."""
    if game_id is not None and kind in GAME_KINDS:
        seat = db.execute(
            select(GameParticipant.autopilot, Game.practice).join(Game, Game.id == GameParticipant.game_id)
            .where(GameParticipant.game_id == game_id, GameParticipant.user_id == user_id)
        ).first()
        if seat and (seat.practice or (seat.autopilot and kind not in STILL_ON_AUTOPILOT)):
            return None
    existing = db.scalar(select(Notification.id).where(Notification.dedup_key == dedup_key))
    if existing:
        return None
    note = Notification(
        user_id=user_id, game_id=game_id, kind=kind, payload=payload, dedup_key=dedup_key[:191]
    )
    try:
        with db.begin_nested():
            db.add(note)
    except IntegrityError:
        return None
    return note


def tell_admins(db: Session, kind: str) -> None:
    """Something of ADMIN_KINDS has just arrived: each admin hears at once, by push and by e-mail.

    What comes within ADMIN_EVERY of a notice waits for the next one, which says how many there are
    when it goes out. Commits what the caller has done first, and then each notice on its own: two
    people writing at once tell the same administrators, and holding several of those rows would end
    in a deadlock. What brought us here is saved by then, so a notice that fails is never its error."""
    db.commit()
    admins = db.scalars(select(User.id).where(User.is_admin.is_(True), User.disabled_at.is_(None))).all()
    for admin_id in admins:
        for channel in ("push", "email"):  # one each: if the e-mail fails, only the e-mail is sent again
            for _ in range(TELL_TRIES):
                try:
                    _tell(db, admin_id, kind, channel)
                    db.commit()
                    break
                except OperationalError:
                    # two at once with the name of a notice just deleted (the old ones are purged): MariaDB
                    # sees a deadlock and undoes one of them, and doing it again is what it asks for
                    db.rollback()
            else:
                log.error("could not write a notice of %s for administrator %d", kind, admin_id)


def _tell(db: Session, admin_id: int, kind: str, channel: str) -> None:
    mine = f"{kind}:{admin_id}:{channel}:"
    last = db.execute(
        select(Notification.id, Notification.status, Notification.next_attempt_at)
        .where(Notification.dedup_key.startswith(mine, autoescape=True)).order_by(Notification.id.desc()).limit(1)
    ).first()
    now = utcnow()
    if last and last.status == "pending" and last.next_attempt_at > now:
        return  # it has not gone out yet, and it counts when it does
    # a pending one that is due may be going out right now without this in it: hence another after it.
    # Named after the one before, so that two people at once add only one.
    note = enqueue(db, admin_id, kind, {"channel": channel}, f"{mine}{last.id if last else 0}")
    if note is not None and last:
        note.next_attempt_at = max(now, last.next_attempt_at + ADMIN_EVERY)


def preferences(db: Session, user_id: int) -> dict[tuple[str, str], bool]:
    prefs = dict(DEFAULT_PREFS)
    for p in db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == user_id)):
        prefs[(p.channel, p.kind)] = p.enabled
    return prefs


def ptas(amount) -> str:
    """Money as the app shows it: "1.500 ptas" (dot for thousands, always "ptas")."""
    try:
        n = int(amount)
    except (TypeError, ValueError):
        return ""
    return f"{n:,}".replace(",", ".") + " ptas"

class Dispatcher:
    def __init__(self, settings: Settings | None = None, notifiers: dict[str, Notifier] | None = None):
        self.settings = settings or get_settings()
        if notifiers is None:
            notifiers = {}
            s = self.settings
            if s.push_enabled:
                notifiers["push"] = WebPushNotifier(s.vapid_private_key, s.vapid_subject)
            if s.email_enabled:
                notifiers["email"] = EmailNotifier(
                    s.smtp_host, s.smtp_port, s.smtp_from, s.smtp_user, s.smtp_password,
                    s.smtp_starttls, s.smtp_ssl, s.smtp_reply_to,
                )
        self.notifiers = notifiers

    # ------------------------------------------------------------ messages

    def _format_deadline(self, iso: str | None, locale: str) -> str:
        if not iso:
            return "—"
        from datetime import datetime

        dt = datetime.fromisoformat(iso).replace(tzinfo=ZoneInfo("UTC"))
        local = dt.astimezone(ZoneInfo(self.settings.timezone))
        return local.strftime("%d/%m %H:%M")

    def build_message(self, note: Notification, user: User) -> Message:
        s, loc, p = self.settings, user.locale, note.payload
        base = s.public_url
        app = s.app_name
        name = user.display_name
        if note.kind in ACCOUNT_KINDS:
            # these only go by e-mail: the subject is also what the letter is headed with
            subject, body = t(loc, f"{note.kind}.subject", app=app), t(loc, f"{note.kind}.body", app=app)
            return Message(
                title=subject, body=body, url=p["link"], subject=subject,
                mail=compose(s, loc, name, t(loc, f"{note.kind}.title"), body, t(loc, f"{note.kind}.button"), p["link"],
                             note=t(loc, f"{note.kind}.note")),
            )
        if note.kind in ADMIN_KINDS:
            title = t(loc, f"{note.kind}.title")
            body = t(loc, f"{note.kind}.body", n=p.get("n", 1))
            url = f"{base}/admin?tab={ADMIN_KINDS[note.kind]}"
            return Message(
                title=title, body=body, url=url, tag=note.kind, subject=f"{title} · {app}",
                mail=compose(s, loc, name, title, body, t(loc, f"{note.kind}.button"), url),
            )
        sq = p.get("square_name") or {}
        params = {
            "game": p.get("game_name", ""),
            "winner": p.get("winner_name") or "—",
            "hours": p.get("hours", ""),
            "minutes": p.get("minutes", ""),
            "deadline": self._format_deadline(p.get("deadline"), loc),
            "from": p.get("from_name") or "—",
            "to": p.get("to_name") or "—",
            "square": sq.get(loc) or sq.get("es") or "",
            "price": ptas(p.get("price")),
            "ends": self._format_deadline(p.get("ends_at"), loc),
            "app": app,
            "version": p.get("version", ""),
        }
        kind = note.kind
        if kind == "trade_result":
            kind = f"trade_result.{p.get('result', 'rejected')}"
        elif kind == "trade_offer" and p.get("counter"):
            kind = "trade_offer.counter"
        elif kind in ("come_back", "autopilot_reminder"):
            kind = f"{kind}.{p.get('variant', 1)}"
        title = t(loc, f"{kind}.title")
        if kind == "turn_reminder" and p.get("minutes", 60) < 55:  # «unas 1 h» would be too much time
            kind = "turn_reminder.minutes"
        body = t(loc, f"{kind}.body", **params)
        url = f"{base}/games/{p['game_public_id']}" if p.get("game_public_id") else f"{base}/"
        if note.kind in FRIEND_KINDS:
            url = f"{base}/friends"
        elif note.kind == "new_version":
            url = f"{base}/news"
        elif note.kind == "feedback_reply":
            url = f"{base}/feedback"
        elif note.kind == "come_back":
            url = f"{base}/games/new"
        return Message(
            title=title, body=body, url=url, tag=f"{note.kind}:{p.get('game_public_id', '')}",
            subject=f"{title} · {app}",
            mail=compose(s, loc, name, title, body, t(loc, f"{note.kind}.button"), url,
                         footer=t(loc, "email.footer", app=app)),
        )

    # ------------------------------------------------------------ delivery

    def deliver(self, db: Session, note: Notification) -> None:
        user = db.get(User, note.user_id)
        if user is None:
            note.status = "skipped"
            return
        now = utcnow()
        if note.kind in ADMIN_KINDS:
            until = quiet_until(user, now)
            if until is not None:
                note.next_attempt_at = until
                return
            waiting = inbox.waiting(db, note.kind)
            if not waiting or not user.is_admin or self._another_due(db, note, now):
                note.status, note.last_error = "skipped", "answered" if not waiting else "joined" if user.is_admin else "not_admin"
                return
            note.payload = {**note.payload, "n": waiting}
        if note.kind in GAME_KINDS:
            if user.away_until and user.away_until > now:
                note.status, note.last_error = "skipped", "away"  # vacation mode
                return
            if note.game_id is not None and is_watching(db, note.game_id, user.id, now):
                note.status, note.last_error = "skipped", "watching"  # the game is open on their screen
                return
            if note.kind == "new_version" and user.last_seen_version == self.settings.version:
                note.status, note.last_error = "skipped", "seen"  # they read the news while it waited
                return
            if note.kind == "game_paused" and not db.scalar(select(Game.paused_at).where(Game.id == note.game_id)):
                note.status, note.last_error = "skipped", "resumed"  # it goes on again already
                return
            if note.kind in ("come_back", "autopilot_reminder"):
                from ..services.comeback import still_true  # noqa: PLC0415 - comeback imports this module

                if not still_true(db, note):
                    note.status, note.last_error = "skipped", "came back"
                    return
            until = quiet_until(user, now)
            if until is not None:
                note.next_attempt_at = until  # quiet hours: try again when they end
                return
        message = self.build_message(note, user)
        note.attempts += 1
        retry_needed = False
        errors: list[str] = []

        if note.kind in ACCOUNT_KINDS:
            channels: list[str] = ["email"]
        else:
            prefs = preferences(db, user.id)
            channels = [c for c in ("push", "email") if prefs.get((c, note.kind), True)]
            if note.kind == "test":
                channels = ["push"]
            elif note.kind in ("come_back", "autopilot_reminder") and not note.payload.get("last"):
                channels = [c for c in channels if c != "email"]  # only the last one may fall back to e-mail
            elif note.payload.get("channel"):
                channels = [note.payload["channel"]]

        for channel in channels:
            notifier = self.notifiers.get(channel)
            if notifier is None:
                continue
            if channel == "push":
                subs = list(db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id)))
                delivered = False
                for sub in subs:
                    rcpt = Recipient(user.id, user.display_name, user.locale,
                                     endpoint=sub.endpoint, p256dh=sub.p256dh, auth=sub.auth)
                    result = notifier.send(rcpt, message)
                    if result.status == Delivery.OK:
                        delivered = True
                        sub.last_success_at = utcnow()
                        sub.failures = 0
                    elif result.status == Delivery.PERMANENT_FAILURE:
                        db.delete(sub)
                        errors.append(result.error or "push permanent failure")
                    else:
                        sub.failures += 1
                        retry_needed = True
                        errors.append(result.error or "push retry")
                if delivered:
                    self._mark_sent(note, "push")
                    return
                if retry_needed:
                    break  # retry push later before falling back to e-mail
            elif channel == "email":
                address = note.payload.get("email") if note.kind in ACCOUNT_KINDS else user.email
                if note.kind not in ACCOUNT_KINDS and user.email_verified_at is None:
                    continue
                rcpt = Recipient(user.id, user.display_name, user.locale, email=address)
                result = notifier.send(rcpt, message)
                if result.status == Delivery.OK:
                    self._mark_sent(note, "email")
                    return
                errors.append(result.error or "email failure")
                if result.status == Delivery.RETRY:
                    retry_needed = True

        note.last_error = "; ".join(errors)[:500] or None
        if retry_needed and note.attempts < MAX_ATTEMPTS:
            note.next_attempt_at = utcnow() + timedelta(seconds=30 * 2 ** (note.attempts - 1))
        elif retry_needed:
            note.status = "failed"
        else:
            # nothing could deliver it (no channel configured / no subscription): give up quietly
            note.status = "skipped" if not errors else "failed"

    @staticmethod
    def _another_due(db: Session, note: Notification, now: datetime) -> bool:
        """The same notice again, later in the queue: after a stop of the worker or the quiet hours, one is enough."""
        channel = note.payload.get("channel")
        return bool(channel and db.scalar(select(Notification.id).where(
            Notification.dedup_key.startswith(f"{note.kind}:{note.user_id}:{channel}:", autoescape=True),
            Notification.id > note.id, Notification.status == "pending", Notification.next_attempt_at <= now).limit(1)))

    @staticmethod
    def _mark_sent(note: Notification, channel: str) -> None:
        note.status = "sent"
        note.channel_used = channel
        note.sent_at = utcnow()
        note.last_error = None

    def process_pending(self, db: Session, limit: int = 50, ids: Iterable[int] | None = None) -> int:
        """Deliver due notifications. Safe to run concurrently (rows are locked, others skipped)."""
        stmt = (
            select(Notification)
            .where(Notification.status == "pending", Notification.next_attempt_at <= utcnow())
            .order_by(Notification.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        if ids is not None:
            stmt = stmt.where(Notification.id.in_(list(ids)))
        notes = list(db.scalars(stmt))
        for note in notes:
            try:
                self.deliver(db, note)
            except Exception as exc:  # never let one bad message block the queue
                log.exception("notification %s failed", note.id)
                note.last_error = str(exc)[:500]
                note.next_attempt_at = utcnow() + timedelta(minutes=5)
                if note.attempts >= MAX_ATTEMPTS:
                    note.status = "failed"
        db.commit()
        return len(notes)
