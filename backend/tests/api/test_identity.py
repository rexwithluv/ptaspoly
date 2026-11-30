"""How you want to be addressed, your pronouns and your @nick (issue #74)."""

from .conftest import API
from .test_games import setup_game


def test_defaults_and_suggestion(register):
    c = register("Ana María", email="anamaria@example.com")
    me = c.get(f"{API}/me").json()
    assert me["address"] == "n" and me["pronouns"] is None and me["username"] is None
    assert me["username_suggestion"] == "anamaria"


def test_set_address_pronouns_and_username(register):
    c = register("Bea")
    r = c.patch(f"{API}/me", json={"address": "f", "pronouns": " ella ", "username": "@Bea_Vigo"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert (me["address"], me["pronouns"], me["username"]) == ("f", "ella", "bea_vigo")
    assert me["username_suggestion"] is None
    assert c.patch(f"{API}/me", json={"pronouns": ""}).json()["pronouns"] is None
    assert c.patch(f"{API}/me", json={"address": "x"}).status_code == 422


def test_username_rules(register):
    a, b = register("Ana"), register("Bea")
    assert a.patch(f"{API}/me", json={"username": "ana"}).status_code == 200
    r = b.patch(f"{API}/me", json={"username": "ANA"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "username_taken"
    for bad, code in (("ab", "bad_username"), ("con espacio", "bad_username"), ("ñandú", "bad_username"),
                      ("soporte", "username_reserved"), ("admin_ana", "username_reserved")):
        r = b.patch(f"{API}/me", json={"username": bad})
        assert r.status_code == 400 and r.json()["detail"]["code"] == code, (bad, r.text)
    # saving your own nick again is fine
    assert a.patch(f"{API}/me", json={"username": "ana"}).status_code == 200
    # the suggestion skips taken names
    assert register("Ana", email="ana2@example.com").get(f"{API}/me").json()["username_suggestion"] == "ana2"


def test_players_carry_their_identity(register):
    game_id, clients, _ = setup_game(register)
    clients[0].patch(f"{API}/me", json={"address": "m", "pronouns": "él", "username": "xoan"})
    players = clients[1].get(f"{API}/games/{game_id}").json()["participants"]
    mine = next(p for p in players if p["username"] == "xoan")
    assert (mine["address"], mine["pronouns"]) == ("m", "él")


def test_export_includes_identity(register):
    c = register("Cris")
    c.patch(f"{API}/me", json={"address": "n", "pronouns": "elle", "username": "cris"})
    profile = c.get(f"{API}/me/export").json()["profile"]
    assert profile["username"] == "cris" and profile["pronouns"] == "elle" and profile["form_of_address"] == "neutral"
