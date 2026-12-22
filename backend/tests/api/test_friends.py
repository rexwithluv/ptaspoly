"""Friends (#26): requests by @nick or code, blocks, suggestions, inviting friends, export and erasure."""

from sqlalchemy import select

from ptaspoly_api.models import Friendship, Notification, UserBlock
from ptaspoly_api.services import friends as friends_svc

from .conftest import API, PASSWORD


def _me(c):
    return c.get(f"{API}/me").json()


def _friends(c):
    r = c.get(f"{API}/friends")
    assert r.status_code == 200, r.text
    return r.json()


def _befriend(a, b):
    nick = _me(b)["username"]
    r = a.post(f"{API}/friends/requests", json={"nick": nick})
    assert r.status_code == 201, r.text
    fid = r.json()["friendship_id"]
    assert b.post(f"{API}/friends/requests/{fid}/accept").status_code == 200
    return fid


def test_request_by_nick_and_accept(register, db):
    a, b = register("Ana"), register("Bea")
    nick = _me(b)["username"]
    found = a.get(f"{API}/friends/lookup", params={"nick": "@" + nick.upper()}).json()
    assert found["name"] == "Bea" and found["relation"] == "none" and "email" not in found
    r = a.post(f"{API}/friends/requests", json={"nick": nick})
    assert r.status_code == 201 and r.json()["relation"] == "sent"
    assert [p["name"] for p in _friends(a)["sent"]] == ["Bea"]
    assert [p["name"] for p in _friends(b)["received"]] == ["Ana"]
    assert db.scalar(select(Notification).where(Notification.kind == "friend_request"))
    # only the person who received it can accept it
    fid = r.json()["friendship_id"]
    assert a.post(f"{API}/friends/requests/{fid}/accept").status_code == 409
    assert b.post(f"{API}/friends/requests/{fid}/accept").status_code == 200
    assert [p["name"] for p in _friends(a)["friends"]] == ["Bea"]
    assert [p["name"] for p in _friends(b)["friends"]] == ["Ana"]
    db.rollback()  # MariaDB keeps the snapshot of the first read (repeatable read): look again
    assert db.scalar(select(Notification).where(Notification.kind == "friend_accepted"))
    assert a.post(f"{API}/friends/requests", json={"nick": nick}).status_code == 409  # already friends


def test_request_by_code_and_crossed_requests(register):
    a, b = register("Ana"), register("Bea")
    code = _friends(b)["code"]
    assert len(code) == 8
    r = a.post(f"{API}/friends/requests", json={"code": code.lower()})
    assert r.status_code == 201
    # Bea asks Ana back instead of accepting: that is a yes
    r = b.post(f"{API}/friends/requests", json={"nick": _me(a)["username"]})
    assert r.status_code == 201 and r.json()["relation"] == "friend"
    # a new code replaces the old one
    new = b.post(f"{API}/friends/code").json()["code"]
    assert new != code
    assert a.get(f"{API}/friends/lookup", params={"code": code}).status_code == 404
    assert a.get(f"{API}/friends/lookup", params={"code": new}).json()["relation"] == "friend"


def test_nobody_is_found_by_email_or_by_themselves(register):
    a, _ = register("Ana"), register("Bea")
    assert a.get(f"{API}/friends/lookup", params={"nick": "bea@example.com"}).status_code == 404
    assert a.get(f"{API}/friends/lookup").status_code == 400
    assert a.post(f"{API}/friends/requests", json={"nick": _me(a)["username"]}).status_code == 400
    assert a.post(f"{API}/friends/requests", json={}).status_code == 422


def test_reject_cancel_and_unfriend(register, db):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    r = a.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]})
    assert b.delete(f"{API}/friends/{r.json()['friendship_id']}").status_code == 204  # rejected
    assert _friends(a)["sent"] == []
    r = a.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]})
    assert a.delete(f"{API}/friends/{r.json()['friendship_id']}").status_code == 204  # cancelled
    fid = _befriend(a, b)
    assert c.delete(f"{API}/friends/{fid}").status_code == 404  # not hers
    assert b.delete(f"{API}/friends/{fid}").status_code == 204  # no longer friends
    assert _friends(a)["friends"] == [] and db.scalar(select(Friendship)) is None


def test_block_is_silent_and_ends_the_friendship(register, db):
    a, b = register("Ana"), register("Bea")
    _befriend(a, b)
    r = b.post(f"{API}/friends/blocks", json={"nick": _me(a)["username"]})
    assert r.status_code == 201
    assert _friends(a)["friends"] == [] and _friends(b)["friends"] == []
    assert [p["name"] for p in _friends(b)["blocked"]] == ["Ana"]
    # for Ana, Bea now looks like someone who does not exist
    assert a.get(f"{API}/friends/lookup", params={"nick": _me(b)["username"]}).status_code == 404
    assert a.post(f"{API}/friends/requests", json={"code": _friends(b)["code"]}).status_code == 404
    # Bea cannot ask Ana either while she keeps the block
    assert b.post(f"{API}/friends/requests", json={"nick": _me(a)["username"]}).status_code == 409
    assert b.delete(f"{API}/friends/blocks/{r.json()['block_id']}").status_code == 204
    assert a.get(f"{API}/friends/lookup", params={"nick": _me(b)["username"]}).json()["relation"] == "none"


def test_block_by_id_only_for_people_you_know(register):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    stranger = _me(c)["id"]
    assert a.post(f"{API}/friends/blocks", params={"user_id": stranger}).status_code == 404
    a.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]})
    assert b.post(f"{API}/friends/blocks", params={"user_id": _me(a)["id"]}).status_code == 201
    assert _friends(b)["received"] == []


def test_suggestions_are_people_you_played_with(register):
    a, b, c, d = register("Ana"), register("Bea"), register("Cris"), register("Dani")
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()
    for x in (b, c):
        assert x.post(f"{API}/games/{room['id']}/join", json={}).status_code == 200
    other = a.post(f"{API}/games", json={"name": "Otra"}).json()
    assert c.post(f"{API}/games/{other['id']}/join", json={}).status_code == 200
    names = [s["name"] for s in _friends(a)["suggestions"]]
    assert names == ["Cris", "Bea"]  # two games together first
    assert _friends(a)["suggestions"][0]["games_together"] == 2
    _befriend(a, c)
    assert [s["name"] for s in _friends(a)["suggestions"]] == ["Bea"]
    assert "Dani" not in [s["name"] for s in _friends(a)["suggestions"]]
    assert d  # Dani never played with Ana


def test_invite_friends_to_a_room(register, db):
    a, b, c, d = register("Ana"), register("Bea"), register("Cris"), register("Dani")
    _befriend(a, b)
    _befriend(a, c)
    bea, cris, dani = _me(b)["id"], _me(c)["id"], _me(d)["id"]
    # straight away when creating the room: only friends are seated
    room = a.post(f"{API}/games", json={"name": "Con amigas", "friends": [bea, dani]}).json()
    names = [p["name"] for p in a.get(f"{API}/games/{room['id']}").json()["participants"]]
    assert names == ["Ana", "Bea"]
    note = db.scalar(select(Notification).where(Notification.kind == "friend_invite"))
    assert note.user_id == bea and note.payload["game_public_id"] == room["id"]
    # later, from the room
    r = a.post(f"{API}/friends/invite/{room['id']}", json={"user_ids": [cris, bea]})
    assert r.status_code == 200 and r.json()["added"] == [cris]
    # Bea can leave if she does not want to play
    assert b.post(f"{API}/games/{room['id']}/leave").status_code in (200, 204)
    # someone outside the room cannot invite into it
    assert d.post(f"{API}/friends/invite/{room['id']}", json={"user_ids": [bea]}).status_code == 403


def test_invite_respects_full_rooms_and_blocks(register):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    _befriend(a, b)
    _befriend(a, c)
    room = a.post(f"{API}/games", json={"name": "Pequeña", "settings": {"max_players": 2}}).json()
    r = a.post(f"{API}/friends/invite/{room['id']}", json={"user_ids": [_me(b)["id"], _me(c)["id"]]})
    assert r.json()["added"] == [_me(b)["id"]]
    assert a.post(f"{API}/friends/invite/{room['id']}", json={"user_ids": [_me(c)["id"]]}).status_code == 409
    # a block ends the friendship, so the invitation is skipped
    c.post(f"{API}/friends/blocks", json={"nick": _me(a)["username"]})
    room2 = a.post(f"{API}/games", json={"name": "Otra"}).json()
    assert a.post(f"{API}/friends/invite/{room2['id']}", json={"user_ids": [_me(c)["id"]]}).json()["added"] == []


def test_limits(register, db, monkeypatch):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    monkeypatch.setattr(friends_svc, "MAX_PENDING_SENT", 1)
    assert a.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]}).status_code == 201
    r = a.post(f"{API}/friends/requests", json={"nick": _me(c)["username"]})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "too_many_requests_pending"
    # sending the same one again is harmless
    assert a.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]}).status_code == 201


def test_export_and_erasure(register, db):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    _befriend(a, b)
    a.post(f"{API}/friends/requests", json={"nick": _me(c)["username"]})
    b.post(f"{API}/friends/blocks", params={"user_id": _me(a)["id"]})
    data = a.get(f"{API}/me/export").json()["friends"]
    assert "friend_code" in data  # made the first time Friends is opened
    assert [(r["name"], r["sent_by_me"]) for r in data["requests"]] == [("Cris", True)]
    assert b.get(f"{API}/me/export").json()["friends"]["blocked"][0]["name"] == "Ana"
    assert a.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code == 204
    db.expire_all()
    assert db.scalar(select(Friendship)) is None and db.scalar(select(UserBlock)) is None
    assert _friends(b)["blocked"] == [] and _friends(c)["received"] == []


def test_new_notices_have_their_own_preferences(register):
    c = register("Ana")
    kinds = {p["kind"] for p in c.get(f"{API}/me/notifications").json()["preferences"]}
    assert {"friend_request", "friend_accepted", "friend_invite"} <= kinds


def test_requests_waiting_are_counted_in_me(register):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    assert _me(b)["friend_requests"] == 0
    a.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]})
    r = c.post(f"{API}/friends/requests", json={"nick": _me(b)["username"]})
    assert _me(b)["friend_requests"] == 2 and _me(a)["friend_requests"] == 0  # sent ones do not count
    b.post(f"{API}/friends/blocks", json={"nick": _me(c)["username"]})
    assert _me(b)["friend_requests"] == 1  # nor people you blocked
    fid = _friends(b)["received"][0]["friendship_id"]
    b.post(f"{API}/friends/requests/{fid}/accept")
    assert _me(b)["friend_requests"] == 0
    assert r.status_code == 201


def test_request_by_id_only_for_people_you_played_with(register):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()
    assert b.post(f"{API}/games/{room['id']}/join", json={}).status_code == 200
    bea = _friends(a)["suggestions"][0]
    r = a.post(f"{API}/friends/requests", params={"user_id": bea["id"]})
    assert r.status_code == 201 and r.json()["relation"] == "sent"
    cris = _me(c)["id"]  # never played together: as if Cris did not exist
    assert a.post(f"{API}/friends/requests", params={"user_id": cris}).status_code == 404
    assert a.post(f"{API}/friends/requests").status_code == 400
