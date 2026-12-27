"""The boards' soundtracks (v3.1): the administration uploads and manages them, everybody signed in hears them."""

from __future__ import annotations

import tempfile

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import get_current_user, log_security_event
from ..services import soundtrack as svc
from ..services import two_factor as tf
from ..services.games import error
from .admin import require_admin

router = APIRouter(tags=["soundtrack"])

# a track never changes (another file is another track): the browser keeps it, but only for this person
CACHE = "private, max-age=604800, immutable"


class TrackIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    active: bool | None = None
    moment: svc.Moment | None = None


@router.get("/soundtrack/{board_id}")
def soundtrack(board_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """What plays on this board and when. A moment without any: the game's own music."""
    return {"tracks": [{"id": t.id, "title": t.title, "moment": t.moment} for t in svc.tracks(db, board_id)]}


@router.get("/soundtrack/tracks/{track_id}/audio")
def audio(track_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The sound, whole or the part asked for (an iPhone only plays what can be asked for in parts)."""
    track = svc.get(db, track_id)
    if not track.active and not tf.acts_as_admin(user):
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    kind, size = track.content_type, track.size
    part = svc.byte_range(request.headers.get("range"), size)
    db.close()  # the bytes come with sessions of their own
    first, last = part or (0, size - 1)
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(last - first + 1), "Cache-Control": CACHE,
               "Vary": "Cookie", "Content-Disposition": "inline"}
    if part:
        headers["Content-Range"] = f"bytes {first}-{last}/{size}"
    return StreamingResponse(svc.read(track_id, first, last), media_type=kind, headers=headers,
                             status_code=status.HTTP_206_PARTIAL_CONTENT if part else status.HTTP_200_OK)


@router.get("/admin/soundtrack")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Every track of every board, and how much room is left."""
    return svc.overview(db)


@router.post("/admin/soundtrack", status_code=status.HTTP_201_CREATED)
async def upload(
    request: Request, board: str = Query(max_length=40), title: str = Query(max_length=200), moment: svc.Moment = "game",
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    """The file as it is, in the body. It waits on disk while it arrives, then goes to the database in chunks."""
    admin_id = admin.id
    declared = request.headers.get("content-length", "")

    def before():
        svc.check_room(db, board, int(declared) if declared.isdecimal() else 0)
        db.rollback()  # no connection held while the file travels

    await run_in_threadpool(before)
    with tempfile.TemporaryFile() as f:
        size = 0
        async for data in request.stream():
            size += len(data)
            if size > svc.MAX_BYTES:
                raise error("track_too_big", status.HTTP_413_CONTENT_TOO_LARGE)
            await run_in_threadpool(f.write, data)

        def save():
            track = svc.add(db, board, moment, title, f, size)
            log_security_event(db, request, "admin_added_track", admin_id, detail=f"track:{track.id} {board}")
            db.commit()
            return svc.serialize(track)

        return await run_in_threadpool(save)


@router.patch("/admin/soundtrack/{track_id}")
def change(
    track_id: int, body: TrackIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    """Another name, another moment, or whether it plays."""
    track = svc.get(db, track_id)
    if body.title is not None:
        track.title = svc.clean_title(body.title)
    if body.active is not None:
        track.active = body.active
    if body.moment is not None:
        track.moment = body.moment
    log_security_event(db, request, "admin_changed_track", admin.id, detail=f"track:{track.id}")
    db.commit()
    return svc.serialize(track)


@router.delete("/admin/soundtrack/{track_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(track_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    track = svc.get(db, track_id)
    log_security_event(db, request, "admin_deleted_track", admin.id, detail=f"track:{track.id} {track.board_id}")
    svc.remove(db, track)
    db.commit()
