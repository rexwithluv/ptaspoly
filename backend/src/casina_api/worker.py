"""Background worker: expires turns, sends reminders, delivers the notification outbox, purges data.

Run with ``python -m casina_api.worker``. Every step is idempotent and uses row locks with
SKIP LOCKED, so an accidental second worker (e.g. during a rolling update) is harmless.
"""

from __future__ import annotations

import logging
import signal
import time
from pathlib import Path

from casina_engine import SecureDice

from .db import get_sessionmaker, utcnow
from .notifications.dispatcher import Dispatcher, purge_old_notifications
from .security import purge_rate_limits
from .services.accounts import purge_expired
from .services.auctions import resolve_due
from .services.games import run_timeouts, send_reminders
from .services.trades import expire_offers
from .settings import get_settings

log = logging.getLogger("casina.worker")
HEARTBEAT = Path("/tmp/casina-worker-heartbeat")  # noqa: S108 - checked by the liveness probe
PURGE_EVERY_SECONDS = 6 * 3600


class Worker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.dispatcher = Dispatcher(self.settings)
        self.dice = SecureDice()
        self.sessions = get_sessionmaker()
        self.running = True
        self.last_purge = 0.0

    def tick(self) -> None:
        with self.sessions() as db:
            n = run_timeouts(db, self.dice)
            if n:
                log.info("auto-played %d expired turn(s)", n)
        with self.sessions() as db:
            n = resolve_due(db, self.dice)
            if n:
                log.info("closed %d auction(s)", n)
        with self.sessions() as db:
            expire_offers(db)
        with self.sessions() as db:
            send_reminders(db)
        with self.sessions() as db:
            self.dispatcher.process_pending(db)
        if time.monotonic() - self.last_purge > PURGE_EVERY_SECONDS:
            with self.sessions() as db:
                purge_expired(db)
                purge_old_notifications(db)
                purge_rate_limits(db)
                db.commit()
            self.last_purge = time.monotonic()
            log.info("purged expired data")

    def run(self) -> None:
        log.info(
            "worker started (push=%s, email=%s)", self.settings.push_enabled, self.settings.email_enabled
        )
        while self.running:
            started = time.monotonic()
            try:
                self.tick()
                HEARTBEAT.write_text(utcnow().isoformat())
            except Exception:
                log.exception("worker tick failed")
            elapsed = time.monotonic() - started
            time.sleep(max(0.5, self.settings.worker_poll_seconds - elapsed))
        log.info("worker stopped")

    def stop(self, *_args) -> None:
        self.running = False


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    worker = Worker()
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run()


if __name__ == "__main__":
    main()
