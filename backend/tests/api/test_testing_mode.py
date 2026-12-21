"""The e2e test helpers exist only in test mode, and test mode only on localhost."""

import pytest

from ptaspoly_api.main import create_app
from ptaspoly_api.settings import get_settings

from .conftest import API, PASSWORD, create_invite, make_client


@pytest.fixture
def test_mode(monkeypatch, db_reset):
    monkeypatch.setenv("PTASPOLY_TEST_MODE", "true")
    monkeypatch.setenv("PTASPOLY_PUBLIC_URL", "http://localhost:8080")
    get_settings.cache_clear()
    yield create_app()
    monkeypatch.undo()
    get_settings.cache_clear()


def test_helpers_absent_by_default(register):
    a = register("Ana")
    assert a.post(f"{API}/test/dice", json={"rolls": [[1, 2]]}).status_code == 404


def test_test_mode_refused_outside_localhost(monkeypatch):
    monkeypatch.setenv("PTASPOLY_TEST_MODE", "true")
    monkeypatch.setenv("PTASPOLY_PUBLIC_URL", "https://ptaspoly.rexwithluv.dev")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="only allowed"):
            create_app()
    finally:
        monkeypatch.delenv("PTASPOLY_TEST_MODE")
        monkeypatch.delenv("PTASPOLY_PUBLIC_URL")
        get_settings.cache_clear()


def test_scripted_dice_and_state_patch(test_mode):

    clients = []
    for name in ("Ana", "Bea"):
        c = make_client(test_mode)
        r = c.post(f"{API}/auth/register", json={
            "code": create_invite(), "email": f"{name.lower()}@example.com", "password": PASSWORD,
            "display_name": name, "locale": "es", "accept_legal": True, "adult": True,
        })
        assert r.status_code == 201, r.text
        clients.append(c)
    a, b = clients
    gid = a.post(f"{API}/games", json={"name": "Prueba"}).json()["id"]
    b.post(f"{API}/games/{gid}/join", json={})
    game = a.post(f"{API}/games/{gid}/start").json()
    first = next(c for c, p in zip(clients, ("Ana", "Bea"), strict=True)
                 if c.get(f"{API}/games/{gid}").json()["my_turn"])
    me = next(p["engine_id"] for p in first.get(f"{API}/games/{gid}").json()["participants"] if p["is_me"])
    # the next roll is the scripted one: 2 + 4 = 6 -> square 6
    assert first.post(f"{API}/test/dice", json={"rolls": [[2, 4]]}).status_code == 204
    g = first.post(f"{API}/games/{gid}/actions", json={"type": "roll", "version": first.get(f"{API}/games/{gid}").json()["version"]}).json()["game"]
    assert next(p for p in g["state"]["players"] if p["id"] == me)["position"] == 6
    # set-up: money and owners
    r = first.post(f"{API}/test/games/{gid}/state", json={"players": {me: {"cash": 77}}, "properties": {"s01": {"owner": me, "level": 0}}})
    assert r.status_code == 200, r.text
    state = r.json()["state"]
    assert next(p for p in state["players"] if p["id"] == me)["cash"] == 77
    assert state["properties"]["s01"]["owner"] == me
    # a state that breaks the invariants is refused
    bad = first.post(f"{API}/test/games/{gid}/state", json={"properties": {"s01": {"owner": "nobody"}}})
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "invalid_test_state"
    assert game["status"] == "active"


def test_every_queued_roll_is_used_in_order(test_mode):
    clients = []
    for name in ("Ana", "Bea"):
        c = make_client(test_mode)
        assert c.post(f"{API}/auth/register", json={
            "code": create_invite(), "email": f"{name.lower()}@example.com", "password": PASSWORD,
            "display_name": name, "locale": "es", "accept_legal": True, "adult": True,
        }).status_code == 201
        clients.append(c)
    a, b = clients
    gid = a.post(f"{API}/games", json={"name": "Prueba"}).json()["id"]
    b.post(f"{API}/games/{gid}/join", json={})
    a.post(f"{API}/games/{gid}/start")
    for rolls in ([[2, 4]], [[1, 3]], [[1, 2]]):
        current = next(c for c in clients if c.get(f"{API}/games/{gid}").json()["my_turn"])
        g = current.get(f"{API}/games/{gid}").json()
        me = next(p["engine_id"] for p in g["participants"] if p["is_me"])
        before = next(p for p in g["state"]["players"] if p["id"] == me)["position"]
        current.post(f"{API}/test/dice", json={"rolls": rolls})
        g = current.post(f"{API}/games/{gid}/actions", json={"type": "roll", "version": g["version"]}).json()["game"]
        after = next(p for p in g["state"]["players"] if p["id"] == me)["position"]
        assert after == (before + sum(rolls[0])) % 40, (rolls, before, after)
        for action in ("decline", "end_turn"):
            if action in g["allowed_actions"]:
                g = current.post(f"{API}/games/{gid}/actions", json={"type": action, "version": g["version"]}).json()["game"]
