"""Images in the game chat (#253): upload, who sees them, what the server refuses and cleans."""

import base64
import struct
import zlib

import pytest
from sqlalchemy import func, select

from ptaspoly_api.models import GameMessage, GameMessageImage, Report
from ptaspoly_api.services import images, retention
from ptaspoly_api.services import messages as messages_svc

from .conftest import API, PASSWORD
from .test_games import setup_game


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(w=3, h=2, text=b"") -> bytes:
    """A tiny real PNG (grey pixels); `text` adds a tEXt chunk, which the server must drop."""
    raw = b"".join(b"\x00" + b"\x80" * w for _ in range(h))
    extra = _chunk(b"tEXt", b"Comment\x00" + text) if text else b""
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + extra
            + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b""))


def jpeg_with_exif(w=40, h=30) -> bytes:
    """The markers of a JPEG with an EXIF block (GPS and all) and a comment: only the structure counts."""
    def seg(marker, payload):
        return bytes((0xFF, marker)) + struct.pack(">H", len(payload) + 2) + payload
    return (b"\xff\xd8" + seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
            + seg(0xE1, b"Exif\x00\x00GPS 42.2406N 8.7207W") + seg(0xFE, b"hecho en Vigo")
            + seg(0xC0, b"\x08" + struct.pack(">HH", h, w) + b"\x01\x01\x11\x00")
            + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"\x12\x34\x56" + b"\xff\xd9")


def webp_with_exif(w=16, h=9) -> bytes:
    def chunk(kind, payload):
        return kind + struct.pack("<I", len(payload)) + payload + (b"\x00" if len(payload) & 1 else b"")
    vp8x = bytes((0x08 | 0x04, 0, 0, 0)) + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    vp8l = b"\x2f" + ((w - 1) | ((h - 1) << 14)).to_bytes(4, "little") + b"\x00\x00\x00"
    body = chunk(b"VP8X", vp8x) + chunk(b"VP8L", vp8l) + chunk(b"EXIF", b"GPS 42N 8W") + chunk(b"XMP ", b"<x/>")
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def send(c, gid, data: bytes, text=""):
    return c.post(f"{API}/games/{gid}/messages", json={"text": text, "image": b64(data)})


def _me(c):
    return c.get(f"{API}/me").json()


def test_send_a_picture_and_the_table_sees_it(register):
    gid, (a, b, c), _ = setup_game(register)
    r = send(a, gid, png())
    assert r.status_code == 201, r.text
    msg = r.json()
    assert msg["text"] == "" and msg["image"] == {"width": 3, "height": 2, "type": "image/png", "expired": False}
    with_text = send(a, gid, png(5, 4), text="  mira esto  ").json()
    assert with_text["text"] == "mira esto" and with_text["image"]["width"] == 5
    # Bea gets it in the wall, counted as unread like any message, and can open it
    assert b.get(f"{API}/games/{gid}").json()["unread_messages"] == 2
    wall = b.get(f"{API}/games/{gid}/messages").json()
    assert [m["image"]["height"] for m in wall] == [2, 4]
    img = b.get(f"{API}/games/{gid}/messages/{msg['id']}/image")
    assert img.status_code == 200 and img.content == png()
    assert img.headers["content-type"] == "image/png"
    assert img.headers["cache-control"] == "private, max-age=86400"
    assert img.headers["x-content-type-options"] == "nosniff"
    assert c.get(f"{API}/games/{gid}/messages/{with_text['id']}/image").status_code == 200
    # a text message has no picture
    plain = a.post(f"{API}/games/{gid}/messages", json={"text": "hola"}).json()
    assert plain["image"] is None
    assert b.get(f"{API}/games/{gid}/messages/{plain['id']}/image").status_code == 404


def test_only_the_table_gets_the_picture(register):
    admin = register("Admin", admin=True)
    gid, (a, b, _), _ = setup_game(register)
    mid = send(a, gid, png()).json()["id"]
    url = f"{API}/games/{gid}/messages/{mid}/image"
    # someone from outside, and the administration (it watches games as a spectator): not found
    assert register("Dora").get(url).status_code == 404
    assert admin.get(url).status_code == 404
    assert admin.get(f"{API}/admin/messages/{mid}/image").status_code == 404  # nobody reported it
    spectator = admin.get(f"{API}/admin/games/{gid}").json()
    assert "messages" not in spectator and "image" not in str(spectator)
    # a message id from another game does not leak through this one
    other = a.post(f"{API}/games", json={"name": "Otra"}).json()["id"]
    assert a.get(f"{API}/games/{other}/messages/{mid}/image").status_code == 404
    # someone who blocked the author does not get it either
    assert b.post(f"{API}/friends/blocks", params={"user_id": _me(a)["id"]}).status_code == 201
    assert b.get(url).status_code == 404


def test_an_open_room_shows_pictures_only_to_the_people_seated(register):
    a, b = register("Ana"), register("Bea")
    gid = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    mid = send(a, gid, png()).json()["id"]
    # Bea has the link but has not sat down: the room's wall is open to her, its pictures are not
    visitor_wall = b.get(f"{API}/games/{gid}/messages").json()
    assert visitor_wall[0]["image"] is None
    r = b.get(f"{API}/games/{gid}/messages/{mid}/image")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "not_in_game"
    assert b.post(f"{API}/games/{gid}/join", json={}).status_code == 200
    assert b.get(f"{API}/games/{gid}/messages").json()[0]["image"]["type"] == "image/png"
    assert b.get(f"{API}/games/{gid}/messages/{mid}/image").status_code == 200


@pytest.mark.parametrize("data", [
    b"GIF89a\x01\x00\x01\x00\x00\x00\x00;",  # a real image type the chat does not take
    b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
    b"%PDF-1.7 nada que ver",
    b"\x89PNG\r\n\x1a\n" + b"\x00" * 6,  # a PNG signature and nothing behind it
    b"\xff\xd8\xff\xe0\x00\x10JFIF",  # a JPEG cut short
    b"",
])
def test_what_is_not_an_image_is_refused(register, data):
    gid, (a, _, _), _ = setup_game(register)
    r = send(a, gid, data)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "image_invalid", r.text


def test_bad_base64_and_sizes(register, db):
    gid, (a, _, _), _ = setup_game(register)
    r = a.post(f"{API}/games/{gid}/messages", json={"image": "esto no es base64!"})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "image_invalid"
    # just over the limit: refused as too big (the browser shrinks pictures well under it)
    big = png() + b"\x00" * (images.MAX_BYTES - len(png()) + 1)
    r = send(a, gid, big)
    assert r.status_code == 413 and r.json()["detail"]["code"] == "image_too_big"
    # far over it: the request itself is refused
    assert send(a, gid, b"\x00" * (images.MAX_BYTES * 2)).status_code == 422
    # far too many pixels for something the app made
    assert send(a, gid, png(5000, 1)).json()["detail"]["code"] == "image_invalid"
    # nothing was stored, and an empty message is still empty
    assert a.post(f"{API}/games/{gid}/messages", json={}).json()["detail"]["code"] == "message_empty"
    db.rollback()
    assert db.scalar(select(func.count()).select_from(GameMessage)) == 0


def test_metadata_is_removed(register):
    gid, (a, b, _), _ = setup_game(register)
    for data, kind, size in ((jpeg_with_exif(), "image/jpeg", (40, 30)), (webp_with_exif(), "image/webp", (16, 9)),
                             (png(text=b"GPS 42N"), "image/png", (3, 2))):
        r = send(a, gid, data)
        assert r.status_code == 201, r.text
        assert r.json()["image"] == {"width": size[0], "height": size[1], "type": kind, "expired": False}
        served = b.get(f"{API}/games/{gid}/messages/{r.json()['id']}/image").content
        assert b"GPS" not in served and b"Exif" not in served and b"hecho en Vigo" not in served
        assert images.sniff(served) == kind and images.clean(served).width == size[0]
    webp = b.get(f"{API}/games/{gid}/messages/{r.json()['id'] - 1}/image").content
    assert webp[20] & 0x0C == 0 and struct.unpack("<I", webp[4:8])[0] == len(webp) - 8
    assert png() == images.clean(png(text=b"GPS 42N")).data


def test_deleting_the_message_erases_the_picture(register, db):
    gid, (a, b, _), _ = setup_game(register)
    mid = send(a, gid, png(), text="ups").json()["id"]
    assert a.delete(f"{API}/games/{gid}/messages/{mid}").status_code == 204
    assert b.get(f"{API}/games/{gid}/messages/{mid}/image").status_code == 404
    gone = b.get(f"{API}/games/{gid}/messages").json()[0]
    assert gone["deleted"] and gone["image"] is None
    db.rollback()
    assert db.scalar(select(func.count()).select_from(GameMessageImage)) == 0


def test_limits(register, monkeypatch):
    gid, (a, b, _), _ = setup_game(register)
    codes = [send(a, gid, png()).status_code for _ in range(messages_svc.IMAGES_BURST[0] + 1)]
    assert codes[:-1] == [201] * messages_svc.IMAGES_BURST[0] and codes[-1] == 429
    # a full game: no more pictures there (text still works)
    monkeypatch.setattr(messages_svc, "IMAGES_PER_GAME", 2)
    r = send(b, gid, png())
    assert r.status_code == 409 and r.json()["detail"]["code"] == "image_limit_game"
    assert b.post(f"{API}/games/{gid}/messages", json={"text": "vale"}).status_code == 201
    # the daily allowance, across games
    monkeypatch.setattr(messages_svc, "IMAGES_PER_GAME", 50)
    monkeypatch.setattr(messages_svc, "IMAGES_PER_DAY", 1)
    assert send(b, gid, png()).status_code == 201
    r = send(b, gid, png())
    assert r.status_code == 429 and r.json()["detail"]["code"] == "image_limit_day"


def test_report_a_picture_and_the_administration_deletes_it(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, c), _ = setup_game(register)
    mid = send(a, gid, png()).json()["id"]
    r = b.post(f"{API}/reports", json={"kind": "wall_message", "id": mid, "reason": "contenido_sexual"})
    assert r.status_code == 201, r.text
    (rep,) = admin.get(f"{API}/admin/reports").json()["reports"]
    assert rep["message"]["image"] == {"width": 3, "height": 2, "type": "image/png", "expired": False}
    # the administration sees the reported picture, and only that one, never cached
    seen = admin.get(f"{API}/admin/messages/{mid}/image")
    assert seen.status_code == 200 and seen.content == png() and "no-store" in seen.headers["cache-control"]
    assert b.get(f"{API}/admin/messages/{mid}/image").status_code == 403
    assert b.delete(f"{API}/admin/messages/{mid}/image").status_code == 403
    # deleting it hides the message for everyone and resolves the report
    assert admin.delete(f"{API}/admin/messages/{mid}/image").status_code == 204
    for who in (a, b, c):
        m = who.get(f"{API}/games/{gid}/messages").json()[0]
        assert m["hidden"] and m["image"] is None
    assert c.get(f"{API}/games/{gid}/messages/{mid}/image").status_code == 404
    assert admin.get(f"{API}/admin/messages/{mid}/image").status_code == 404
    rep = admin.get(f"{API}/admin/reports", params={"status": "resolved"}).json()["reports"][0]
    assert rep["action"] == "message_hidden" and rep["message"]["image"] is None
    db.rollback()
    assert db.scalar(select(func.count()).select_from(GameMessageImage)) == 0
    assert db.scalar(select(Report.status)) == "resolved"


def test_export_erasure_and_retention(register, db):
    gid, (a, b, _), _ = setup_game(register)
    send(b, gid, png(), text="mi foto")
    send(a, gid, png(4, 4))
    export = b.get(f"{API}/me/export").json()
    (mine,) = [m for g in export["games"] for m in g["my_wall_messages"]]
    assert mine["image"] == "data:image/png;base64," + b64(png())
    r = b.request("DELETE", f"{API}/me", json={"password": PASSWORD})
    assert r.status_code in (200, 204), r.text
    db.rollback()
    assert db.scalars(select(GameMessageImage.width)).all() == [4]  # only Ana's is left
    game_id = db.scalar(select(GameMessage.game_id))
    retention.delete_games(db, [game_id])
    db.commit()
    assert db.scalar(select(func.count()).select_from(GameMessageImage)) == 0


def test_all_the_pictures_together_have_a_ceiling(register, monkeypatch):
    from ptaspoly_api.settings import get_settings

    gid, (a, b, _), _ = setup_game(register)
    assert get_settings().chat_images_max_mb == 60
    monkeypatch.setenv("PTASPOLY_CHAT_IMAGES_MAX_MB", "0")  # pictures off
    get_settings.cache_clear()
    try:
        r = send(a, gid, png())
        assert r.status_code == 409 and r.json()["detail"]["code"] == "image_storage_full"
        assert a.post(f"{API}/games/{gid}/messages", json={"text": "sin fotos"}).status_code == 201
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    assert send(b, gid, png()).status_code == 201


def _end(db, public_id, days_ago, archived=False):
    """The game ended (or the administration archived it) that many days ago."""
    from datetime import timedelta

    from sqlalchemy import update

    from ptaspoly_api.db import utcnow
    from ptaspoly_api.models import Game

    when = utcnow() - timedelta(days=days_ago)
    values = {"archived_at": when, "status": "abandoned"} if archived else {"finished_at": when, "status": "finished"}
    db.execute(update(Game).where(Game.public_id == public_id).values(**values))
    db.commit()


def test_pictures_expire_some_days_after_the_game_ends(register, db):
    gid, (a, b, c), _ = setup_game(register)
    old = send(a, gid, png(), text="del principio").json()["id"]
    recent = a.post(f"{API}/games", json={"name": "Reciente"}).json()["id"]
    assert b.post(f"{API}/games/{recent}/join", json={}).status_code == 200
    assert c.post(f"{API}/games/{recent}/join", json={}).status_code == 200
    assert a.post(f"{API}/games/{recent}/start").status_code == 200
    kept = send(b, recent, png(4, 4)).json()["id"]
    lobby = a.post(f"{API}/games", json={"name": "Sala archivada"}).json()["id"]
    archived = send(a, lobby, png(5, 5)).json()["id"]
    playing_gid, (a2, b2, _), _ = setup_game(lambda name: register(name + "2"))
    playing = send(a2, playing_gid, png()).json()["id"]  # another game, still being played
    _end(db, gid, days_ago=31)
    _end(db, recent, days_ago=29)
    _end(db, lobby, days_ago=31, archived=True)
    db.rollback()
    assert retention.purge(db)["chat_images"] == 2
    db.commit()
    assert retention.purge(db)["chat_images"] == 0  # once
    db.commit()
    # the wall says so instead of the picture; the text stays
    m = b.get(f"{API}/games/{gid}/messages").json()[0]
    assert m["text"] == "del principio" and m["image"]["expired"] and not m["deleted"]
    assert b.get(f"{API}/games/{gid}/messages/{old}/image").status_code == 404
    assert a.get(f"{API}/games/{lobby}/messages/{archived}/image").status_code == 404
    assert c.get(f"{API}/games/{recent}/messages/{kept}/image").status_code == 200
    assert b2.get(f"{API}/games/{playing_gid}/messages/{playing}/image").status_code == 200
    # no new pictures in a game whose pictures already expired; text is fine
    r = send(b, gid, png())
    assert r.status_code == 409 and r.json()["detail"]["code"] == "image_game_over"
    assert b.post(f"{API}/games/{gid}/messages", json={"text": "qué partida"}).status_code == 201
    assert send(b, recent, png()).status_code == 201  # ended 29 days ago: still allowed
    # the bytes are gone from the database, and from the export
    db.rollback()
    rows = db.scalars(select(GameMessageImage).where(GameMessageImage.message_id.in_([old, archived]))).all()
    assert [(r.data, r.size) for r in rows] == [(None, 0), (None, 0)] and all(r.expired_at for r in rows)
    export = a.get(f"{API}/me/export").json()
    (mine,) = [x for g in export["games"] if g["game_id"] == gid for x in g["my_wall_messages"]]
    assert "image" not in mine and mine["image_expired_at"]
    # a report of an expired picture shows it expired, with nothing to look at
    admin = register("Admin", admin=True)
    assert b.post(f"{API}/reports", json={"kind": "wall_message", "id": old, "reason": "otro"}).status_code == 201
    rep = admin.get(f"{API}/admin/reports").json()["reports"][0]
    assert rep["message"]["image"]["expired"]
    assert admin.get(f"{API}/admin/messages/{old}/image").status_code == 404


def test_the_privacy_policy_tells_how_long_pictures_stay(client):
    from ptaspoly_api.services.accounts import legal_versions
    from ptaspoly_api.settings import get_settings

    days = get_settings().retention_chat_image_days
    assert days == 30 and legal_versions()["privacy"] >= 6
    for locale, word in (("es", "imágenes"), ("gl", "imaxes")):
        text = client.get(f"{API}/legal/privacy", params={"locale": locale}).json()["markdown"]
        assert word in text and f"{days} d" in text, locale
