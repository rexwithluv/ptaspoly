"""The boards' soundtracks (v3.1): the tracks the administration uploads for each moment of a board's games.

They live in the database, like the chat's pictures, but cut in chunks: saving and serving one never has
more than a chunk of it in memory. Music is not a rule: it also plays in the games under way.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import BinaryIO, Literal

from fastapi import status
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from ptaspoly_engine import list_boards

from ..db import get_sessionmaker
from ..models import SoundtrackChunk, SoundtrackTrack
from ..settings import get_settings
from .audio import BadAudio, inspect
from .games import error

# when a track plays: the game as such, or one of the moments with music of their own (lib/soundtrack.ts decides which)
Moment = Literal["game", "auction", "jail", "pray", "night", "end"]

MB = 1024 * 1024
MAX_BYTES = 10 * MB
MAX_TOTAL = 150 * MB
MAX_TITLE = 80
CHUNK = 256 * 1024  # with 1 MB, twenty people pressing play at once took the server to its memory limit


def serialize(t: SoundtrackTrack) -> dict:
    return {"id": t.id, "board_id": t.board_id, "moment": t.moment, "title": t.title, "size": t.size, "seconds": t.seconds, "active": t.active}


def tracks(db: Session, board_id: str | None = None) -> list[SoundtrackTrack]:
    """Every track in the order they arrived; of one board, only the ones that play."""
    q = select(SoundtrackTrack).order_by(SoundtrackTrack.id)
    if board_id is not None:
        q = q.where(SoundtrackTrack.board_id == board_id, SoundtrackTrack.active)
    return list(db.scalars(q))


def used(db: Session) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(SoundtrackTrack.size), 0))) or 0)


def overview(db: Session) -> dict:
    return {"tracks": [serialize(t) for t in tracks(db)], "used": used(db), "max_total": MAX_TOTAL, "max_bytes": MAX_BYTES}


def clean_title(title: str) -> str:
    title = " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", title).split())[:MAX_TITLE].strip()
    if not title:
        raise error("title_missing", status.HTTP_422_UNPROCESSABLE_CONTENT)
    return title


def check_room(db: Session, board_id: str, size: int) -> None:
    """Whether a file of this size can go to this board: asked before it travels and again when it is here."""
    if board_id not in list_boards(get_settings().config_dir):
        raise error("board_not_found", status.HTTP_404_NOT_FOUND)
    if size > MAX_BYTES:
        raise error("track_too_big", status.HTTP_413_CONTENT_TOO_LARGE)
    if used(db) + size > MAX_TOTAL:
        raise error("soundtrack_full", status.HTTP_409_CONFLICT)


def add(db: Session, board_id: str, moment: Moment, title: str, f: BinaryIO, size: int) -> SoundtrackTrack:
    title = clean_title(title)
    check_room(db, board_id, size)
    try:
        kind, seconds = inspect(f, size)
    except BadAudio as e:
        raise error("not_audio", status.HTTP_422_UNPROCESSABLE_CONTENT) from e
    track = SoundtrackTrack(board_id=board_id, moment=moment, title=title, content_type=kind, size=size, seconds=seconds, active=True)
    db.add(track)
    db.flush()
    f.seek(0)
    for seq in range((size + CHUNK - 1) // CHUNK):
        db.execute(insert(SoundtrackChunk).values(track_id=track.id, seq=seq, data=f.read(CHUNK)))
    return track


def get(db: Session, track_id: int) -> SoundtrackTrack:
    track = db.get(SoundtrackTrack, track_id)
    if track is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    return track


def remove(db: Session, track: SoundtrackTrack) -> None:
    db.execute(delete(SoundtrackChunk).where(SoundtrackChunk.track_id == track.id))
    db.delete(track)


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """The part a «Range» header asks for, both ends included; None for the whole file (or a header we do not follow)."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").replace(" ", ""))
    if not m or not (m[1] or m[2]) or len(header or "") > 60:
        return None
    if not m[1]:  # the last n bytes
        first, last = max(0, size - int(m[2])), size - 1
    else:
        first, last = int(m[1]), min(int(m[2]) if m[2] else size - 1, size - 1)
        if m[2] and int(m[2]) < first:
            return None
    if first > last or first >= size:
        raise error("bad_range", status.HTTP_416_RANGE_NOT_SATISFIABLE)
    return first, last


def read(track_id: int, first: int, last: int) -> Iterator[bytes]:
    """Those bytes, a chunk at a time, each with a session of its own: whoever listens on a slow
    connection holds none of the database's while the chunk travels."""
    for seq in range(first // CHUNK, last // CHUNK + 1):
        with get_sessionmaker()() as db:
            data = db.scalar(select(SoundtrackChunk.data).where(SoundtrackChunk.track_id == track_id, SoundtrackChunk.seq == seq))
        if data is None:
            return  # deleted meanwhile: the player goes on to the next track
        start = seq * CHUNK
        yield data[max(0, first - start):last - start + 1]
