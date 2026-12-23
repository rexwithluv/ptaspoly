"""How you want to be addressed, your pronouns and your @nick (issue #74)."""

from .conftest import API
from .test_games import setup_game


def test_defaults_and_suggestion(register):
    c = register("Ana María", email="anamaria@example.com")
    me = c.get(f"{API}/me").json()
    # a new account gets a free @nick made from its name (it can change it)
    assert me["address"] == "n" and me["pronouns"] is None and me["username"] == "anamaria"
    assert me["username_suggestion"] is None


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
    assert register("Ana", email="ana2@example.com").get(f"{API}/me").json()["username"] == "ana2"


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


def _register(app, **extra):
    from .conftest import PASSWORD, create_invite, make_client

    c = make_client(app)
    body = {"code": create_invite(), "email": f"{extra.get('display_name', 'x').lower()}@example.com",
            "password": PASSWORD, "display_name": "Xoán", "locale": "es", "accept_legal": True, "adult": True, **extra}
    return c, c.post(f"{API}/auth/register", json=body)


def test_register_with_identity(app):
    c, r = _register(app, display_name="Xoán", address="m", pronouns="él", username="@Xoan_Vigo")
    assert r.status_code == 201, r.text
    me = r.json()["user"]
    assert (me["address"], me["pronouns"], me["username"]) == ("m", "él", "xoan_vigo")


def test_register_without_nick_gets_one(app):
    _, r = _register(app, display_name="Uxía")
    me = r.json()["user"]
    assert me["address"] == "n" and me["username"] == "uxia" and me["pronouns"] is None


def test_register_rejects_bad_or_taken_nick(app):
    _, r = _register(app, display_name="Ana", username="ana")
    assert r.status_code == 201
    _, r = _register(app, display_name="Bea", username="ANA")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "username_taken"
    _, r = _register(app, display_name="Cris", username="soporte")
    assert r.status_code == 400 and r.json()["detail"]["code"] == "username_reserved"


def test_retired_skins_become_new_ones(register, db):
    """ria -> casina, minimal/moderno -> rua (#45), duro -> tradicional (#215), both when an old app sends them and when stored."""
    from sqlalchemy import select

    from ptaspoly_api.models import User

    c = register("Tema")
    r = c.patch(f"{API}/me", json={"ui_prefs": {"theme": "ria"}})
    assert r.status_code == 200 and r.json()["ui_prefs"]["theme"] == "casina"
    assert c.patch(f"{API}/me", json={"ui_prefs": {"theme": "burbuja"}}).json()["ui_prefs"]["theme"] == "burbuja"
    assert c.patch(f"{API}/me", json={"ui_prefs": {"theme": "nope"}}).status_code == 422
    user = db.scalar(select(User).where(User.display_name == "Tema"))
    user.ui_prefs = {"theme": "moderno", "sound": False}
    db.commit()
    me = c.get(f"{API}/me").json()["ui_prefs"]
    assert me["theme"] == "rua" and me["sound"] is False
    user.ui_prefs = {"theme": "duro", "sound": False}
    db.commit()
    assert c.get(f"{API}/me").json()["ui_prefs"]["theme"] == "tradicional"
    # an app from before still sends it
    assert c.patch(f"{API}/me", json={"ui_prefs": {"theme": "duro"}}).json()["ui_prefs"]["theme"] == "tradicional"
