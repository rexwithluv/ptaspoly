"""Tokens of a board's own: handed out in the room, swapped there, and gone when the board changes."""

from sqlalchemy import update

from ptaspoly_api.models import PIECES, Game
from ptaspoly_api.services.pieces import BOARD_PIECES

from .conftest import API

OWN = BOARD_PIECES["boyberry"]


def _room(client, **more):
    r = client.post(f"{API}/games", json={"name": "Noche", "board_id": "boyberry", **more})
    assert r.status_code == 201, r.text
    return r.json()


def _code(r):
    return r.status_code, r.json()["detail"]["code"]


def test_everyone_gets_a_free_one_with_its_colour(register):
    a, b = register("Ana"), register("Bea")
    a.patch(f"{API}/me", json={"piece": "crab", "avatar_color": "#0072b2"})
    gid = _room(a, bots=4)["id"]
    game = b.post(f"{API}/games/{gid}/join", json={}).json()
    seats = game["participants"]
    assert len(seats) == 6 and len({p["piece"] for p in seats}) == 6
    assert all(p["color"] == OWN[p["piece"]] for p in seats)
    assert game["pieces"] == [{"piece": k, "color": c} for k, c in OWN.items()]
    # the usual token and colour stay as they were, and other boards know nothing of these
    me = a.get(f"{API}/me").json()
    assert (me["piece"], me["avatar_color"]) == ("crab", "#0072b2")
    assert a.patch(f"{API}/me", json={"piece": "berry"}).status_code == 400
    other = a.post(f"{API}/games", json={"name": "Otra"}).json()
    assert other["pieces"] == [] and other["participants"][0]["piece"] == "crab"
    assert _code(a.post(f"{API}/games/{other['id']}/piece", json={"piece": "cow"})) == (409, "piece_unavailable")


def test_swapping_it_in_the_room(register):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    gid = _room(a, piece="berry")["id"]
    assert _code(b.post(f"{API}/games/{gid}/join", json={"piece": "berry"})) == (400, "piece_unavailable")
    b.post(f"{API}/games/{gid}/join", json={"piece": "fan"})
    game = b.post(f"{API}/games/{gid}/piece", json={"piece": "heel"}).json()
    mine = next(p for p in game["participants"] if p["is_me"])
    assert (mine["piece"], mine["color"]) == ("heel", OWN["heel"])
    # the one you left is free again; the one someone holds is not, nor one of another board
    assert a.post(f"{API}/games/{gid}/piece", json={"piece": "fan"}).status_code == 200
    assert _code(b.post(f"{API}/games/{gid}/piece", json={"piece": "fan"})) == (409, "piece_unavailable")
    assert _code(b.post(f"{API}/games/{gid}/piece", json={"piece": "crab"})) == (409, "piece_unavailable")
    # tapping your own changes nothing
    assert b.post(f"{API}/games/{gid}/piece", json={"piece": "heel"}).json()["version"] == game["version"] + 1
    assert _code(c.post(f"{API}/games/{gid}/piece", json={"piece": "lips"})) == (403, "not_in_game")
    # once it starts, it stays
    started = a.post(f"{API}/games/{gid}/start").json()
    assert started["pieces"] == []
    assert _code(b.post(f"{API}/games/{gid}/piece", json={"piece": "lips"})) == (409, "game_already_started")


def test_a_rematch_on_another_board_seats_everyone_with_a_token_of_that_board(register, db):
    a, b = register("Ana"), register("Bea")
    a.patch(f"{API}/me", json={"piece": "crab"})
    b.patch(f"{API}/me", json={"piece": "crab"})  # the same usual one: whoever comes second gets another
    gid = _room(a, bots=2)["id"]
    b.post(f"{API}/games/{gid}/join", json={})
    a.post(f"{API}/games/{gid}/start")

    def finish(public_id):
        db.execute(update(Game).where(Game.public_id == public_id).values(status="finished"))
        db.commit()

    finish(gid)
    old = {p["name"]: p["piece"] for p in a.get(f"{API}/games/{gid}").json()["participants"]}
    everyone = [p["id"] for p in a.get(f"{API}/games/{gid}").json()["participants"]]
    # the same board: everyone keeps theirs
    again = a.post(f"{API}/games/{gid}/rematch").json()
    assert {p["name"]: p["piece"] for p in again["participants"]} == old
    # the usual board, and back
    default = a.post(f"{API}/games/{gid}/rematch", json={"name": "Tui", "board_id": "default", "invite": everyone}).json()
    pieces = {p["name"]: p["piece"] for p in default["participants"]}
    assert len(pieces) == 4 and len(set(pieces.values())) == 4 and set(pieces.values()) <= set(PIECES)
    assert pieces["Ana"] == "crab"
    a.post(f"{API}/games/{default['id']}/start")
    finish(default["id"])
    everyone = [p["id"] for p in a.get(f"{API}/games/{default['id']}").json()["participants"]]
    back = a.post(f"{API}/games/{default['id']}/rematch", json={"name": "Noche", "board_id": "boyberry", "invite": everyone}).json()
    pieces = [p["piece"] for p in back["participants"]]
    assert len(pieces) == 4 and len(set(pieces)) == 4 and set(pieces) <= set(OWN)
