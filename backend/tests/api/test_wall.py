"""The game wall (mural): plain-text messages, unread counters, no push."""

from sqlalchemy import select

from ptaspoly_api.models import GameMessage, Notification

from .conftest import API, PASSWORD
from .test_games import setup_game


def test_post_read_and_delete(register, db):
    gid, (a, b, c), _ = setup_game(register)
    r = a.post(f"{API}/games/{gid}/messages", json={"text": "  ¿Quién me vende #Teis?  \n\n\n\nVenga  "})
    assert r.status_code == 201, r.text
    msg = r.json()
    assert msg["text"] == "¿Quién me vende #Teis?\n\nVenga" and msg["mine"]
    # Bea sees it as unread, in the game and in her list; Ana does not (it is hers)
    assert b.get(f"{API}/games/{gid}").json()["unread_messages"] == 1
    assert a.get(f"{API}/games/{gid}").json()["unread_messages"] == 0
    assert next(g for g in b.get(f"{API}/games").json() if g["id"] == gid)["unread_messages"] == 1
    listing = b.get(f"{API}/games/{gid}/messages").json()
    assert [m["text"] for m in listing] == [msg["text"]] and not listing[0]["mine"]
    assert b.post(f"{API}/games/{gid}/messages/read", json={"id": msg["id"]}).status_code == 204
    assert b.get(f"{API}/games/{gid}").json()["unread_messages"] == 0
    # only the author can delete; the text is erased
    assert b.delete(f"{API}/games/{gid}/messages/{msg['id']}").status_code == 403
    assert a.delete(f"{API}/games/{gid}/messages/{msg['id']}").status_code == 204
    gone = c.get(f"{API}/games/{gid}/messages").json()[0]
    assert gone["deleted"] and gone["text"] is None
    db.rollback()
    assert db.scalar(select(GameMessage.text)) == ""
    # never a notification
    assert not db.scalars(select(Notification).where(Notification.kind.like("%message%"))).all()


def test_only_players_can_read_or_write(register):
    gid, (a, _, _), _ = setup_game(register)
    outsider = register("Dora")
    assert outsider.get(f"{API}/games/{gid}/messages").status_code == 404
    assert outsider.post(f"{API}/games/{gid}/messages", json={"text": "hola"}).status_code == 404
    assert a.post(f"{API}/games/{gid}/messages", json={"text": "   \n  "}).json()["detail"]["code"] == "message_empty"


def test_rate_limited(register):
    gid, (a, _, _), _ = setup_game(register)
    codes = [a.post(f"{API}/games/{gid}/messages", json={"text": f"m{i}"}).status_code for i in range(14)]
    assert codes[:12] == [201] * 12 and codes[-1] == 429


def test_paging(register):
    gid, (a, b, _), _ = setup_game(register)
    ids = [a.post(f"{API}/games/{gid}/messages", json={"text": f"m{i}"}).json()["id"] for i in range(5)]
    assert [m["id"] for m in b.get(f"{API}/games/{gid}/messages", params={"limit": 2}).json()] == ids[-2:]
    assert [m["id"] for m in b.get(f"{API}/games/{gid}/messages", params={"after": ids[2]}).json()] == ids[3:]
    assert [m["id"] for m in b.get(f"{API}/games/{gid}/messages", params={"before": ids[2], "limit": 1}).json()] == [ids[1]]


def test_account_deletion_erases_messages_and_export_includes_them(register, db):
    gid, (a, b, _), _ = setup_game(register)
    b.post(f"{API}/games/{gid}/messages", json={"text": "un secreto"})
    export = b.get(f"{API}/me/export").json()
    assert any(m["text"] == "un secreto" for g in export["games"] for m in g["my_wall_messages"])
    r = b.request("DELETE", f"{API}/me", json={"password": PASSWORD})
    assert r.status_code in (200, 204), r.text
    db.rollback()
    assert db.scalar(select(GameMessage.text)) == ""
    assert a.get(f"{API}/games/{gid}/messages").json()[0]["deleted"]
