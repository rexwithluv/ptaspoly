"""Background worker: expires turns, plays the bots, sends reminders, delivers the notification outbox, purges data.

Run with ``python -m ptaspoly_api.worker``. Every step is idempotent and uses row locks with
SKIP LOCKED, so an accidental second worker (e.g. during a rolling update) is harmless.
"""

from __future__ import annotations

import logging
import signal
import threading
import time
from pathlib import Path

import httpx

from ptaspoly_engine import SecureDice

from .db import get_sessionmaker, utcnow
from .logs import setup_logging
from .notifications.dispatcher import Dispatcher
from .services import access, achievements, bots, changelog, mailbox_issues, prayers, retention
from .services.auctions import resolve_answered, resolve_due
from .services.games import run_timeouts, send_reminders
from .services.trades import expire_offers
from .settings import get_settings

log = logging.getLogger("ptaspoly.worker")
HEARTBEAT = Path("/tmp/ptaspoly-worker-heartbeat")  # noqa: S108 - checked by the liveness probe
PURGE_EVERY_SECONDS = 6 * 3600
PING_EVERY_SECONDS = 5 * 60


class Worker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.dispatcher = Dispatcher(self.settings)
        self.dice = SecureDice()
        self.sessions = get_sessionmaker()
        self.running = True
        self.mailbox = mailbox_issues.Mailbox(self.sessions, self.settings)
        self.mailbox_thread: threading.Thread | None = None
        self.last_purge = 0.0
        self.last_ping = float("-inf")  # the first ping goes out at once, whatever the uptime
        self.failing = False
        self.announced = False  # everyone knows about the running version (#339)

    def ping(self, failed: bool = False) -> None:
        """Tell the dead man's switch (Healthchecks.io style) we are alive, or that a tick failed.

        Sent every PING_EVERY_SECONDS and whenever the state changes. Never raises.
        """
        url = self.settings.healthcheck_worker_url
        if not url:
            return
        now = time.monotonic()
        if failed == self.failing and now - self.last_ping < PING_EVERY_SECONDS:
            return
        try:
            httpx.get(url.rstrip("/") + ("/fail" if failed else ""), timeout=10)
            self.last_ping, self.failing = now, failed
        except httpx.HTTPError as exc:
            log.warning("health check ping failed: %s", exc)

    def tick(self) -> None:
        with self.sessions() as db:
            n = run_timeouts(db, self.dice)
            if n:
                log.info("auto-played %d expired turn(s)", n)
        with self.sessions() as db:
            n = bots.bid_open_auctions(db, self.dice)
            if n:
                log.info("bots answered %d auction(s)", n)
        with self.sessions() as db:
            n = resolve_due(db, self.dice) + resolve_answered(db, self.dice)
            if n:
                log.info("closed %d auction(s)", n)
        with self.sessions() as db:
            n = prayers.resolve_due(db, self.dice)
            if n:
                log.info("answered %d prayer(s)", n)
        with self.sessions() as db:
            expire_offers(db)
        with self.sessions() as db:
            send_reminders(db)
        with self.sessions() as db:
            achievements.read_games(db)
        if not self.announced:  # everyone of the running version, once
            with self.sessions() as db:
                self.announced = changelog.announce(db) == 0
        with self.sessions() as db:
            self.dispatcher.process_pending(db)
        with self.sessions() as db:
            access.send_mails(db, self.dispatcher.notifiers.get("email"), self.settings)
        if not (self.mailbox_thread and self.mailbox_thread.is_alive()):  # aside: a slow GitHub does not hold the turns
            self.mailbox_thread = threading.Thread(target=self.mailbox.step, name="mailbox", daemon=True)
            self.mailbox_thread.start()
        if time.monotonic() - self.last_purge > PURGE_EVERY_SECONDS:
            with self.sessions() as db:
                removed = retention.purge(db, self.settings)
                db.commit()
            self.last_purge = time.monotonic()
            log.info("purged old data: %s", ", ".join(f"{k}={v}" for k, v in removed.items() if v) or "nothing")

    def run(self) -> None:
        log.info(
            "worker started (push=%s, email=%s)", self.settings.push_enabled, self.settings.email_enabled
        )
        while self.running:
            started = time.monotonic()
            try:
                self.tick()
                HEARTBEAT.write_text(utcnow().isoformat())
                self.ping()
            except Exception:
                log.exception("worker tick failed")
                self.ping(failed=True)
            elapsed = time.monotonic() - started
            time.sleep(max(0.5, self.settings.worker_poll_seconds - elapsed))
        log.info("worker stopped")

    def stop(self, *_args) -> None:
        self.running = False


def main() -> None:
    setup_logging(get_settings().log_format)
    worker = Worker()
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run()


if __name__ == "__main__":
    main()
