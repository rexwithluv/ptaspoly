"""Mentions in the game chat (#217): "@bea" lets Bea know, through the usual notifications."""

from sqlalchemy import select

from ptaspoly_api.models import Notification, PushSubscription, User
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services import mentions
from ptaspoly_api.services.mentions import mentioned_nicks

from .conftest import API, FakeNotifier
from .test_games import setup_game


def _mentions(db, name=None):
    db.rollback()
    stmt = select(Notification).where(Notification.kind == "chat_mention")
    if name:
        stmt = stmt.join(User, User.id == Notification.user_id).where(User.display_name == name)
    return list(db.scalars(stmt))


def _nick(client):
    return client.get(f"{API}/me").json()["username"]


def test_nicks_in_a_text():
    assert mentioned_nicks("@bea, ¿y tú @Cris? @bea otra vez") == ["bea", "cris"]
    # not inside an address or a word, not too short, not glued to more nick letters
    assert mentioned_nicks("ana@example.com x@bea @@bea @ab @bea_2 (@cris)") == ["bea_2", "cris"]
    assert mentioned_nicks("sin menciones") == []


def test_whoever_is_mentioned_gets_one_notice(register, db):
    gid, (a, b, c), _ = setup_game(register)
    bea, cris, ana = _nick(b), _nick(c), _nick(a)
    text = f"@{bea} ¿me vendes #Teis? @{bea.upper()} y @{cris}, que @{ana} paga bien"
    r = a.post(f"{API}/games/{gid}/messages", json={"text": text})
    assert r.status_code == 201, r.text
    assert r.json()["text"] == text  # the text stays as it was written
    notes = _mentions(db)
    # one for Bea even if named twice, one for Cris, none for Ana (she wrote it)
    assert sorted(db.get(User, n.user_id).display_name for n in notes) == ["Bea", "Cris"]
    assert all(n.payload["from_name"] == "Ana" and n.payload["game_public_id"] == gid for n in notes)
    # someone who is not in the game is not a mention
    register("Dora")
    a.post(f"{API}/games/{gid}/messages", json={"text": "@dora ven"})
    assert len(_mentions(db)) == 2


def test_the_notice_text_and_preferences(register, db):
    gid, (a, b, _c), _ = setup_game(register)
    db.rollback()
    bea = db.scalar(select(User).where(User.display_name == "Bea"))
    db.add(PushSubscription(user_id=bea.id, endpoint="https://fcm.googleapis.com/b", endpoint_hash="hb",
                            p256dh="k" * 20, auth="a" * 10))
    db.commit()
    a.post(f"{API}/games/{gid}/messages", json={"text": f"hola @{_nick(b)}"})
    (note,) = _mentions(db, "Bea")
    push, email = FakeNotifier("push"), FakeNotifier("email")
    Dispatcher(notifiers={"push": push, "email": email}).process_pending(db, ids=[note.id])
    db.refresh(note)
    assert note.status == "sent" and note.channel_used == "push"
    assert push.sent[0][1].body == "Ana te menciona en «Partida de prueba». Entra en el chat para leerlo."
    assert push.sent[0][1].url.endswith(f"/games/{gid}")
    # in Galician too
    bea.locale = "gl"
    assert Dispatcher(notifiers={}).build_message(note, bea).body.startswith("Ana menciónate en «Partida de prueba»")
    db.commit()
    # with push turned off for mentions (and e-mail off by default for them), nothing is sent
    r = b.put(f"{API}/me/notifications", json={"preferences": [{"channel": "push", "kind": "chat_mention", "enabled": False}]})
    assert r.status_code == 200, r.text
    prefs = {(p["channel"], p["kind"]): p["enabled"] for p in r.json()["preferences"]}
    assert prefs[("push", "chat_mention")] is False and prefs[("email", "chat_mention")] is False
    a.post(f"{API}/games/{gid}/messages", json={"text": f"@{_nick(b)} otra"})
    push.sent.clear()
    Dispatcher(notifiers={"push": push, "email": email}).process_pending(db, ids=[n.id for n in _mentions(db)])
    assert push.sent == [] and email.sent == []
    assert [n.status for n in _mentions(db, "Bea")] == ["sent", "skipped"]


def test_no_notice_on_autopilot_or_from_someone_you_blocked(register, db):
    gid, (a, b, c), _ = setup_game(register)
    assert b.post(f"{API}/games/{gid}/autopilot", json={"on": True}).status_code == 200
    assert c.post(f"{API}/friends/blocks", json={"nick": _nick(a)}).status_code in (200, 201, 204)
    r = a.post(f"{API}/games/{gid}/messages", json={"text": f"@{_nick(b)} @{_nick(c)} ¿seguís ahí?"})
    assert r.status_code == 201, r.text
    assert _mentions(db) == []
    # once Bea plays herself again, mentions reach her
    assert b.post(f"{API}/games/{gid}/autopilot", json={"on": False}).status_code == 200
    a.post(f"{API}/games/{gid}/messages", json={"text": f"@{_nick(b)} ahora sí"})
    assert [db.get(User, n.user_id).display_name for n in _mentions(db)] == ["Bea"]


def test_mentioning_yourself_is_quiet(register, db):
    gid, (a, _b, _c), _ = setup_game(register)
    a.post(f"{API}/games/{gid}/messages", json={"text": f"nota para mí, @{_nick(a)}"})
    assert _mentions(db) == []


def test_at_most_a_few_people_per_message(register, db, monkeypatch):
    monkeypatch.setattr(mentions, "MAX_NOTIFIED", 1)
    gid, (a, b, c), _ = setup_game(register)
    a.post(f"{API}/games/{gid}/messages", json={"text": f"@{_nick(c)} y @{_nick(b)}"})
    assert [db.get(User, n.user_id).display_name for n in _mentions(db)] == ["Cris"]
