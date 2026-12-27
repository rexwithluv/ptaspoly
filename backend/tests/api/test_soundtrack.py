"""The boards' soundtracks (v3.1): who uploads, what passes for a track, the limits and serving it in parts."""

import io
import struct
from pathlib import Path

import pytest
from sqlalchemy import func, select

from ptaspoly_api.models import SecurityEvent, SoundtrackChunk
from ptaspoly_api.services import soundtrack as svc
from ptaspoly_api.services.audio import BadAudio, inspect

from .conftest import API

# a silent MPEG-1 layer III frame, 128 kbit/s at 44.1 kHz: 417 bytes and 26 ms
FRAME = b"\xff\xfb\x90\x00" + bytes(413)


def mp3(seconds=2.0, tag=b""):
    return tag + FRAME * round(seconds * 44100 / 1152)


def box(name, *inside):
    data = b"".join(inside)
    return struct.pack(">I4s", len(data) + 8, name) + data


def m4a(seconds=3, handler=b"soun", sound=5000):
    mvhd = box(b"mvhd", bytes(12), struct.pack(">II", 1000, seconds * 1000), bytes(80))
    hdlr = box(b"hdlr", bytes(8), handler, bytes(12))
    return box(b"ftyp", b"M4A ", bytes(4)) + box(b"moov", mvhd, box(b"trak", box(b"mdia", hdlr))) + box(b"mdat", bytes(sound))


def _up(c, data, board="default", title="Pista", **more):
    return c.post(f"{API}/admin/soundtrack", params={"board": board, "title": title, **more}, content=data)


def _added(c, data=None, **k):
    r = _up(c, data or mp3(), **k)
    assert r.status_code == 201, r.text
    return r.json()


def _code(r):
    return r.status_code, r.json()["detail"]["code"]


def _playing(c, board="default"):
    return [t["title"] for t in c.get(f"{API}/soundtrack/{board}").json()["tracks"]]


def _audio(c, track_id, span=None):
    return c.get(f"{API}/soundtrack/tracks/{track_id}/audio", headers={"Range": span} if span else {})


@pytest.fixture
def two(register):
    return register("Admin", admin=True), register("Ana")


def test_upload_rename_stop_and_delete(two, db):
    admin, ana = two
    a = _added(admin, title="  Unha \n pista ")
    b = _added(admin, m4a(), board="usc", title="Outra")
    assert (a["title"], a["seconds"], a["active"], a["board_id"]) == ("Unha pista", 2, True, "default")
    assert b["seconds"] == 3
    assert _playing(ana) == ["Unha pista"] and _playing(ana, "usc") == ["Outra"] and _playing(ana, "nada") == []

    r = admin.patch(f"{API}/admin/soundtrack/{a['id']}", json={"title": "Nova", "active": False})
    assert (r.json()["title"], r.json()["active"]) == ("Nova", False)
    # it stops playing for everybody, and only the administration still hears it
    assert _playing(ana) == []
    assert _audio(ana, a["id"]).status_code == 404 and _audio(admin, a["id"]).status_code == 200
    assert _code(admin.patch(f"{API}/admin/soundtrack/{a['id']}", json={"title": "  "})) == (422, "title_missing")

    box_ = admin.get(f"{API}/admin/soundtrack").json()
    assert [t["title"] for t in box_["tracks"]] == ["Nova", "Outra"] and box_["used"] == a["size"] + b["size"]
    assert admin.delete(f"{API}/admin/soundtrack/{a['id']}").status_code == 204
    assert admin.delete(f"{API}/admin/soundtrack/{a['id']}").status_code == 404
    assert db.scalar(select(func.count()).select_from(SoundtrackChunk).where(SoundtrackChunk.track_id == a["id"])) == 0
    kinds = list(db.scalars(select(SecurityEvent.kind).where(SecurityEvent.kind.like("admin_%_track")).order_by(SecurityEvent.id)))
    assert kinds == ["admin_added_track", "admin_added_track", "admin_changed_track", "admin_deleted_track"]


def test_each_track_has_its_moment(two):
    admin, ana = two
    a = _added(admin)
    made = {m: _added(admin, title=m, moment=m)["id"] for m in ("auction", "jail", "pray", "night", "end")}
    assert a["moment"] == "game"
    heard = {t["id"]: t["moment"] for t in ana.get(f"{API}/soundtrack/default").json()["tracks"]}
    assert heard == {a["id"]: "game"} | {i: m for m, i in made.items()}
    path = f"{API}/admin/soundtrack/{a['id']}"
    r = admin.patch(path, json={"moment": "auction"})
    assert (r.json()["moment"], r.json()["title"], r.json()["active"]) == ("auction", "Pista", True)
    assert admin.patch(path, json={"title": "Outra"}).json()["moment"] == "auction"
    assert admin.patch(path, json={"moment": "nada"}).status_code == 422
    assert _up(admin, mp3(), moment="nada").status_code == 422


def test_only_the_administration_manages_and_only_signed_in_people_hear(two, client):
    admin, ana = two
    a = _added(admin)
    path = f"{API}/admin/soundtrack"
    for c, status in ((ana, 403), (client, 401)):
        assert c.get(path).status_code == status
        assert _up(c, mp3()).status_code == status
        assert c.patch(f"{path}/{a['id']}", json={"active": False}).status_code == status
        assert c.delete(f"{path}/{a['id']}").status_code == status
    assert client.get(f"{API}/soundtrack/default").status_code == 401 and _audio(client, a["id"]).status_code == 401


def test_the_whole_track_and_its_parts(two):
    admin, ana = two
    # three chunks, each byte telling where it is
    data = bytearray(mp3(40))
    for i in range(1000, len(data), 417):
        data[i] = i // 417 % 251 if (i % 417) > 3 else data[i]
    data = bytes(data)
    assert 2 * svc.CHUNK < len(data) < 3 * svc.CHUNK
    t = _added(admin, data)["id"]
    whole = _audio(ana, t)
    assert whole.status_code == 200 and whole.content == data
    assert whole.headers["content-type"] == "audio/mpeg" and whole.headers["accept-ranges"] == "bytes"
    assert whole.headers["cache-control"].startswith("private") and whole.headers["content-length"] == str(len(data))
    n, edge = len(data), svc.CHUNK
    for span, first, last in (("bytes=0-1", 0, 1), ("bytes=0-", 0, n - 1), (f"bytes={edge - 5}-{edge + 5}", edge - 5, edge + 5),
                              (f"bytes={edge}-{2 * edge}", edge, 2 * edge), (f"bytes={n - 3}-{n + 900}", n - 3, n - 1), ("bytes=-7", n - 7, n - 1)):
        r = _audio(ana, t, span)
        assert r.status_code == 206 and r.content == data[first:last + 1], span
        assert r.headers["content-range"] == f"bytes {first}-{last}/{n}" and r.headers["content-length"] == str(last - first + 1)
    for span in (f"bytes={n}-", "bytes=-0"):
        assert _code(_audio(ana, t, span)) == (416, "bad_range")
    for span in ("bytes=5-2", "bytes=-", "bytes=0-1,4-5", "lines=1-2"):  # not followed: the whole of it
        assert _audio(ana, t, span).status_code == 200


def test_limits(two, monkeypatch):
    admin, _ = two
    monkeypatch.setattr(svc, "MAX_BYTES", 40_000)
    monkeypatch.setattr(svc, "MAX_TOTAL", 70_000)
    assert _code(_up(admin, mp3(5))) == (413, "track_too_big")
    # a body that does not say how long it is stops being read at the limit
    assert _code(_up(admin, iter([mp3(2)] * 9))) == (413, "track_too_big")
    _added(admin)
    _added(admin)
    assert _code(_up(admin, mp3())) == (409, "soundtrack_full")
    assert _code(_up(admin, mp3(1), board="nada")) == (404, "board_not_found")
    assert len(admin.get(f"{API}/admin/soundtrack").json()["tracks"]) == 2


@pytest.mark.parametrize("data", [
    b"", b"\xff\xfb", b"ID3", b"<html><script>alert(1)</script></html>", b"\x89PNG\r\n\x1a\n" + bytes(900), bytes(5000),
    b"RIFF" + bytes(4) + b"WAVE" + bytes(900), FRAME * 3, m4a(handler=b"vide"), m4a(seconds=0), m4a()[:-100], box(b"ftyp", b"M4A "),
], ids=["empty", "two bytes", "only a tag", "html", "png", "zeros", "wav", "three frames", "video", "no length", "cut", "only the head"])
def test_what_is_not_a_track(two, data):
    admin, _ = two
    assert _code(_up(admin, data)) == (422, "not_audio")
    assert admin.get(f"{API}/admin/soundtrack").json()["tracks"] == []


def test_what_passes_and_how_long_it_lasts():
    tag = b"ID3\x04\x00\x00\x00\x00\x02\x00" + bytes(256)  # 256 bytes of tag
    for data, expected in ((mp3(10), ("audio/mpeg", 10)), (mp3(10, tag), ("audio/mpeg", 10)), (bytes(700) + mp3(4), ("audio/mpeg", 4)),
                           (mp3(4) + b"TAG" + bytes(125), ("audio/mpeg", 4)), (m4a(61), ("audio/mp4", 61))):
        assert inspect(io.BytesIO(data), len(data)) == expected
    with pytest.raises(BadAudio):
        inspect(io.BytesIO(b""), 0)


def test_the_copies_leave_the_sound_out():
    script = (Path(__file__).parents[3] / "deploy/scripts/backup.sh").read_text()
    for table in ("soundtrack_chunks", "soundtrack_tracks"):
        assert f'--ignore-table-data="$DB_NAME.{table}"' in script
