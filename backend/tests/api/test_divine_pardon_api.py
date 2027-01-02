"""«Perdón divino» through the API: the optional rule, the confession and the worker's answer."""

from datetime import timedelta

from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game
from ptaspoly_api.services import prayers

from .conftest import API
from .test_games import act, setup_game
from .test_streetlights_api import broke


def praying_game(register, dice, db):
    gid, (a, b, c), game = setup_game(register, settings={"rules": {"divine_pardon": True}})
    assert game["settings"]["rules"]["divine_pardon"] is True
    broke(db, gid)
    dice.queue = [(1, 3)]  # to the 200 ptas tax with 10 ptas and nothing to sell
    g = act(a, gid, "roll", a.get(f"{API}/games/{gid}/state").json()["version"]).json()["game"]
    return gid, (a, b, c), g


def test_confess_and_pray(register, dice, db):
    gid, (a, b, c), g = praying_game(register, dice, db)
    assert g["state"]["phase"] == "prayer" and g["allowed_actions"] == ["pray", "decline_prayer"]
    assert len(g["state"]["prayer"]["questions"]) == 3
    bad = a.post(f"{API}/games/{gid}/actions", json={"type": "pray", "answers": ["maybe"], "version": g["version"]})
    assert bad.status_code == 422
    short = a.post(f"{API}/games/{gid}/actions", json={"type": "pray", "answers": ["good"], "version": g["version"]})
    assert short.status_code == 422 and short.json()["detail"]["code"] == "confess_everything"
    r = a.post(f"{API}/games/{gid}/actions",
               json={"type": "pray", "answers": ["good", "bad", "good"], "version": g["version"]})
    assert r.status_code == 200, r.text
    state = r.json()["game"]["state"]
    assert state["prayer"]["status"] == "praying" and state["prayer"]["answers"] == ["good", "bad", "good"]
    assert state["prayer"]["until"].endswith("Z")
    row = db.scalar(select(Game).where(Game.public_id == gid))
    db.refresh(row)
    assert row.prayer_until is not None
    assert timedelta(minutes=9) < row.prayer_until - utcnow() <= timedelta(minutes=10)
    # nobody can answer for God
    sneaky = b.post(f"{API}/games/{gid}/actions", json={"type": "resolve_prayer", "version": r.json()["game"]["version"]})
    assert sneaky.status_code == 400 and sneaky.json()["detail"]["code"] == "unknown_action"


def test_the_worker_answers_when_the_time_is_up(register, dice, db):
    gid, (a, b, c), g = praying_game(register, dice, db)
    a.post(f"{API}/games/{gid}/actions", json={"type": "pray", "answers": ["good"] * 3, "version": g["version"]})
    assert prayers.resolve_due(db, dice) == 0  # not yet
    assert prayers.resolve_due(db, dice, now=utcnow() + timedelta(minutes=11)) == 1
    state = a.get(f"{API}/games/{gid}/state").json()["state"]
    assert state["prayer"] is None  # the test dice do not shuffle: the draw comes out «yes»
    events = a.get(f"{API}/games/{gid}/events").json()
    kinds = [e["kind"] for e in (events["events"] if isinstance(events, dict) else events)]
    assert "prayer_started" in kinds and "prayer_answered" in kinds
    row = db.scalar(select(Game).where(Game.public_id == gid))
    db.refresh(row)
    assert row.prayer_until is None


def test_declining(register, dice, db):
    gid, (a, b, c), g = praying_game(register, dice, db)
    r = a.post(f"{API}/games/{gid}/actions", json={"type": "decline_prayer", "version": g["version"]})
    assert r.status_code == 200, r.text
    assert any(e["kind"] == "prayer_declined" for e in r.json()["events"])


def test_off_unless_chosen(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    assert game["settings"]["rules"]["divine_pardon"] is False
    broke(db, gid)
    dice.queue = [(1, 3)]
    g = act(a, gid, "roll", a.get(f"{API}/games/{gid}/state").json()["version"]).json()["game"]
    assert g["state"]["phase"] != "prayer"


def test_new_games_do_not_keep_the_last_two_waiting(register, dice, db):
    gid, (a, b, c), g = praying_game(register, dice, db)
    assert g["state"]["rules"]["prayer_at_once_for_two"] is True
    c.post(f"{API}/games/{gid}/actions", json={"type": "resign", "version": g["version"]})
    g = a.get(f"{API}/games/{gid}/state").json()
    r = a.post(f"{API}/games/{gid}/actions", json={"type": "pray", "answers": ["good"] * 3, "version": g["version"]})
    assert r.status_code == 200, r.text
    assert r.json()["game"]["state"]["prayer"] is None
    assert next(e for e in r.json()["events"] if e["kind"] == "prayer_answered")["data"]["at_once"] is True
    row = db.scalar(select(Game).where(Game.public_id == gid))
    db.refresh(row)
    assert row.prayer_until is None


def test_choosing_who_to_pray_to_at_the_boyberry(register, dice, db):
    gid, (a, b, c), _ = setup_game(register, settings={"rules": {"divine_pardon": True}}, board="boyberry")
    broke(db, gid)
    dice.queue = [(1, 3)]
    g = act(a, gid, "roll", a.get(f"{API}/games/{gid}/state").json()["version"]).json()["game"]
    body = {"type": "pray", "answers": ["good", "bad", "good"], "version": g["version"]}
    bad = a.post(f"{API}/games/{gid}/actions", json={**body, "idol": "nobody"})
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unknown_idol"
    r = a.post(f"{API}/games/{gid}/actions", json={**body, "idol": "ariana"})
    assert r.status_code == 200, r.text
    assert r.json()["game"]["state"]["prayer"]["idol"] == "ariana"
    assert b.get(f"{API}/games/{gid}").json()["state"]["prayer"]["idol"] == "ariana"  # the others see it


def test_the_last_idol_is_remembered_in_the_account(register):
    c = register("Ana")
    assert c.get(f"{API}/me").json()["ui_prefs"]["idol"] == "badgyal"
    assert c.patch(f"{API}/me", json={"ui_prefs": {"idol": "gaga"}}).json()["ui_prefs"]["idol"] == "gaga"
    assert c.patch(f"{API}/me", json={"ui_prefs": {"idol": "nobody"}}).status_code == 422
