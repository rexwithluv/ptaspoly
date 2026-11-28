"""Server-Sent Events: live updates while the app is open.

One stream per open tab: ``GET /me/stream?game=<id>``. Every second it reads the ``activity``
counter of the user's games (cheap: one indexed query) and sends an ``activity`` event when
any of them changed, so clients refetch only what changed. It works for changes made by any
process (API replicas, the worker), because it reads the database.

``game`` marks the user as watching that game: while the stream is open the dispatcher does
not send them push notifications about it (they are already looking at it).

The stream closes itself after a few minutes; EventSource reconnects on its own, which also
re-checks the session cookie.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import timedelta

from fastapi import APIRouter, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select, update

from ..db import get_sessionmaker, utcnow
from ..models import Game, GameParticipant
from ..security import _load_session

router = APIRouter(tags=["stream"])

TICK_SECONDS = 1.0
KEEPALIVE_SECONDS = 20
MAX_SECONDS = 300
PRESENCE_SECONDS = 45  # how long a heartbeat counts as "watching"
RETRY_MS = 3000


def _authenticate(request: Request) -> int | None:
    with get_sessionmaker()() as db:
        session = _load_session(request, db)
        return session.user_id if session else None


def _snapshot(user_id: int, watching: str | None) -> tuple[dict[str, int], bool]:
    """Activity of the user's open games, refreshing presence on the watched one.

    Returns (activity by game id, whether the session is still a participant of ``watching``).
    """
    with get_sessionmaker()() as db:
        rows = db.execute(
            select(Game.public_id, Game.activity, Game.id)
            .join(GameParticipant, GameParticipant.game_id == Game.id)
            .where(GameParticipant.user_id == user_id, Game.status.in_(["lobby", "active", "finished"]))
            .order_by(Game.id.desc())
            .limit(100)
        ).all()
        activity = {public_id: act for public_id, act, _ in rows}
        if watching and watching in activity:
            game_id = next(gid for pid, _, gid in rows if pid == watching)
            db.execute(
                update(GameParticipant)
                .where(GameParticipant.game_id == game_id, GameParticipant.user_id == user_id)
                .values(watching_until=utcnow() + timedelta(seconds=PRESENCE_SECONDS))
            )
            db.commit()
        return activity, bool(watching and watching in activity)


def _stop_watching(user_id: int, watching: str) -> None:
    with get_sessionmaker()() as db:
        game_id = db.scalar(select(Game.id).where(Game.public_id == watching))
        if game_id is not None:
            db.execute(
                update(GameParticipant)
                .where(GameParticipant.game_id == game_id, GameParticipant.user_id == user_id)
                .values(watching_until=None)
            )
            db.commit()


def _event(name: str, data: object) -> str:
    return f"event: {name}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


@router.get("/me/stream")
async def stream(request: Request, game: str | None = Query(default=None, max_length=16)):
    user_id = await run_in_threadpool(_authenticate, request)
    if user_id is None:
        return JSONResponse({"detail": {"code": "not_authenticated"}}, status_code=status.HTTP_401_UNAUTHORIZED)

    async def events() -> AsyncIterator[str]:
        loop = asyncio.get_running_loop()
        started = last_send = loop.time()
        last_presence = -PRESENCE_SECONDS
        known: dict[str, int] | None = None
        yield f"retry: {RETRY_MS}\n\n"
        try:
            while loop.time() - started < MAX_SECONDS:
                if await request.is_disconnected():
                    break
                now = loop.time()
                # refresh presence every ~15 s, not every tick
                heartbeat = game if now - last_presence >= PRESENCE_SECONDS / 3 else None
                activity, _ = await run_in_threadpool(_snapshot, user_id, heartbeat)
                if heartbeat:
                    last_presence = now
                if activity != known:
                    changed = activity if known is None else {
                        k: v for k, v in activity.items() if known.get(k) != v
                    }
                    removed = [] if known is None else [k for k in known if k not in activity]
                    yield _event("activity", {"games": changed, "removed": removed, "full": known is None})
                    known, last_send = activity, now
                elif now - last_send >= KEEPALIVE_SECONDS:
                    yield ": keep-alive\n\n"
                    last_send = now
                await asyncio.sleep(TICK_SECONDS)
        finally:
            if game:
                await run_in_threadpool(_stop_watching, user_id, game)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
