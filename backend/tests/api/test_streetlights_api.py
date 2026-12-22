"""«Noche de farolas» through the API: an optional rule when creating the game, and the choice."""

from sqlalchemy import select

from ptaspoly_api.models import Game

from .conftest import API
from .test_games import act, setup_game


def broke(db, gid, name="Ana", cash=10):
    g = db.scalar(select(Game).where(Game.public_id == gid))
    engine_id = next(p for p in g.participants if p.user.display_name == name).engine_id
    state = dict(g.state)
    state["players"] = [{**p, "cash": cash} if p["id"] == engine_id else p for p in state["players"]]
    g.state = state
    db.commit()


def test_offered_and_chosen(register, dice, db):
    gid, (a, b, c), game = setup_game(register, settings={"rules": {"streetlights": True}})
    assert game["settings"]["rules"]["streetlights"] is True
    broke(db, gid)
    dice.queue = [(1, 3)]  # to the 200 ptas tax with 10 ptas and nothing to sell
    g = act(a, gid, "roll", a.get(f"{API}/games/{gid}/state").json()["version"]).json()["game"]
    assert g["state"]["phase"] == "streetlights" and g["allowed_actions"] == ["pick_streetlight"]
    bad = a.post(f"{API}/games/{gid}/actions", json={"type": "pick_streetlight", "choice": 3, "version": g["version"]})
    assert bad.status_code == 422
    r = a.post(f"{API}/games/{gid}/actions", json={"type": "pick_streetlight", "choice": 0, "version": g["version"]})
    assert r.status_code == 200, r.text
    picked = next(e for e in r.json()["events"] if e["kind"] == "streetlights_picked")
    assert picked["data"]["outcome"] == "generous"  # the test dice do not shuffle
    state = r.json()["game"]["state"]
    me = next(p for p in state["players"] if p["id"] == picked["player"])
    assert me["cash"] == picked["data"]["tip"] and state["streetlights_used"] == [picked["player"]]


def test_off_unless_chosen(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    assert game["settings"]["rules"]["streetlights"] is False
    broke(db, gid)
    dice.queue = [(1, 3)]
    g = act(a, gid, "roll", a.get(f"{API}/games/{gid}/state").json()["version"]).json()["game"]
    assert g["state"]["phase"] != "streetlights"


def test_by_choice_on_your_turn(register, dice, db):
    gid, (a, b, c), game = setup_game(register, settings={"rules": {"streetlights": True, "streetlights_anytime": True}})
    assert game["settings"]["rules"]["streetlights_anytime"] is True
    g = a.get(f"{API}/games/{gid}").json()
    assert "go_streetlights" in g["allowed_actions"]
    other = b.get(f"{API}/games/{gid}").json()
    assert "go_streetlights" not in other["allowed_actions"]
    r = a.post(f"{API}/games/{gid}/actions", json={"type": "go_streetlights", "version": g["version"]})
    assert r.status_code == 200, r.text
    g = r.json()["game"]
    assert g["state"]["phase"] == "streetlights" and g["allowed_actions"] == ["pick_streetlight"]
    r = a.post(f"{API}/games/{gid}/actions", json={"type": "pick_streetlight", "choice": 1, "version": g["version"]})
    picked = next(e for e in r.json()["events"] if e["kind"] == "streetlights_picked")
    assert picked["data"]["outcome"] == "fair" and picked["data"]["amount"] == 200 and picked["data"]["free"] is True
    g = r.json()["game"]
    assert g["state"]["phase"] == "awaiting_roll" and "go_streetlights" not in g["allowed_actions"]


def test_by_choice_not_without_the_option(register, dice, db):
    gid, (a, b, c), game = setup_game(register, settings={"rules": {"streetlights": True}})
    assert game["settings"]["rules"]["streetlights_anytime"] is False
    g = a.get(f"{API}/games/{gid}").json()
    assert "go_streetlights" not in g["allowed_actions"]
    r = a.post(f"{API}/games/{gid}/actions", json={"type": "go_streetlights", "version": g["version"]})
    assert r.status_code == 422 and "rule_disabled" in r.text
