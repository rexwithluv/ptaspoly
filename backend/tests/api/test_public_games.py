"""Public rooms (#34): «Find a game», joining limits, and the creator removing someone from the room."""

from datetime import timedelta

from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game, LobbyRemoval
from ptaspoly_api.services import retention

from .conftest import API


def _room(client, name="Sala abierta", public=True, settings=None):
    r = client.post(f"{API}/games", json={"name": name, "public": public, "settings": settings or {}})
    assert r.status_code == 201, r.text
    return r.json()


def _listed(client):
    return [g["name"] for g in client.get(f"{API}/games/public").json()["games"]]


def test_rooms_are_private_unless_asked(register):
    a, b = register("Ana"), register("Bea")
    room = _room(a, "Solo con enlace", public=False)
    assert room["public"] is False
    assert _listed(b) == []
    open_room = _room(a, "Abierta", settings={"rules": {"streetlights": True}, "max_players": 4})
    assert open_room["public"] is True
    data = b.get(f"{API}/games/public").json()
    (row,) = data["games"]
    assert row["name"] == "Abierta" and row["max_players"] == 4 and row["creator"] == "Ana"
    assert row["players"][0]["name"] == "Ana" and row["players"][0]["piece"]
    assert row["rules"] == ["streetlights"] and row["locale"] == "es"
    assert row["board_name"]["es"] and len(row["board_colors"]) > 0
    assert data["joined"] == 0 and data["max_joined"] == 5
    # the list of your games says which ones are public
    assert {g["name"]: g["public"] for g in a.get(f"{API}/games").json()} == {"Solo con enlace": False, "Abierta": True}


def test_the_list_hides_yours_full_started_old_and_archived(register, db):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    full = _room(a, "Llena", settings={"max_players": 2})
    started = _room(a, "Empezada")
    old = _room(a, "Vieja")
    archived = _room(a, "Archivada")
    _room(a, "Buena")
    mine = _room(c, "De Cris")
    assert c.post(f"{API}/games/{full['id']}/join", json={}).status_code == 200
    assert c.post(f"{API}/games/{started['id']}/join", json={}).status_code == 200
    assert a.post(f"{API}/games/{started['id']}/start").status_code == 200
    db.execute(update(Game).where(Game.public_id == old["id"]).values(created_at=utcnow() - timedelta(days=15)))
    db.execute(update(Game).where(Game.public_id == archived["id"]).values(archived_at=utcnow()))
    db.commit()
    assert _listed(b) == ["De Cris", "Buena"]  # newest first
    assert "De Cris" not in _listed(c) and "Buena" in _listed(c)
    assert b.post(f"{API}/games/{mine['id']}/join", json={}).status_code == 200
    assert _listed(b) == ["Buena"]  # rooms you are in are not offered again


def test_at_most_five_public_rooms_at_a_time(register):
    hosts = [register(f"Host{i}") for i in range(6)]
    b = register("Bea")
    rooms = [_room(h, f"Sala {i}") for i, h in enumerate(hosts)]
    for room in rooms[:5]:
        assert b.post(f"{API}/games/{room['id']}/join", json={}).status_code == 200
    r = b.post(f"{API}/games/{rooms[5]['id']}/join", json={})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "too_many_public_rooms"
    # private rooms (a friend's link) do not count
    private = _room(hosts[0], "Privada", public=False)
    assert b.post(f"{API}/games/{private['id']}/join", json={}).status_code == 200
    # leaving one frees a place
    assert b.post(f"{API}/games/{rooms[0]['id']}/leave").status_code == 204
    assert b.post(f"{API}/games/{rooms[5]['id']}/join", json={}).status_code == 200


def test_the_creator_removes_someone_and_they_cannot_come_back(register, db):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    room = _room(a)
    gid = room["id"]
    b.post(f"{API}/games/{gid}/join", json={})
    c.post(f"{API}/games/{gid}/join", json={})
    parts = {p["name"]: p["id"] for p in a.get(f"{API}/games/{gid}").json()["participants"]}
    # only the creator, and never themselves
    assert c.post(f"{API}/games/{gid}/participants/{parts['Bea']}/remove").status_code == 403
    assert a.post(f"{API}/games/{gid}/participants/{parts['Ana']}/remove").status_code == 400
    assert a.post(f"{API}/games/{gid}/participants/{parts['Bea']}/remove").status_code == 204
    names = [p["name"] for p in a.get(f"{API}/games/{gid}").json()["participants"]]
    assert names == ["Ana", "Cris"]
    r = b.post(f"{API}/games/{gid}/join", json={})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "removed_from_room"
    assert "Sala abierta" not in _listed(b)
    # once it started, nobody is removed any more
    a.post(f"{API}/games/{gid}/start")
    assert a.post(f"{API}/games/{gid}/participants/{parts['Cris']}/remove").status_code == 409
    # deleting the room (retention) takes the removals with it
    retention.delete_games(db, [db.scalar(select(Game.id).where(Game.public_id == gid))])
    db.commit()
    assert db.scalar(select(LobbyRemoval)) is None


def test_rematch_keeps_the_choice(register, dice, db):
    a, b = register("Ana"), register("Bea")
    room = _room(a)
    gid = room["id"]
    b.post(f"{API}/games/{gid}/join", json={})
    a.post(f"{API}/games/{gid}/start")
    db.execute(update(Game).where(Game.public_id == gid).values(status="finished"))
    db.commit()
    again = a.post(f"{API}/games/{gid}/rematch")
    assert again.status_code == 201 and again.json()["public"] is True
