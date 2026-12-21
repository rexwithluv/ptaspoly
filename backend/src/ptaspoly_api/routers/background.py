import logging

from ..db import get_sessionmaker
from ..notifications.dispatcher import Dispatcher
from ..services import access

log = logging.getLogger(__name__)
_dispatcher: Dispatcher | None = None
ENABLED = True  # tests switch this off and drive the dispatcher explicitly


def dispatch_now() -> None:
    """Best-effort immediate delivery after a commit; the worker is the safety net."""
    global _dispatcher
    if not ENABLED:
        return
    try:
        _dispatcher = _dispatcher or Dispatcher()
        with get_sessionmaker()() as db:
            _dispatcher.process_pending(db, limit=20)
        with get_sessionmaker()() as db:
            access.send_mails(db, _dispatcher.notifiers.get("email"), _dispatcher.settings)
    except Exception:  # the worker will retry
        log.exception("immediate dispatch failed")
