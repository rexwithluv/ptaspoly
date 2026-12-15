"""@nick checked while typing (#111): free, taken, yours, format, reserved, suggestions and a limit."""

from .conftest import API, make_client


def check(client, nick):
    r = client.get(f"{API}/users/nick-available", params={"nick": nick})
    assert r.status_code == 200, r.text
    return r.json()


def test_free_taken_and_yours(register):
    ana = register("Ana")
    assert ana.patch(f"{API}/me", json={"username": "ana"}).status_code == 200
    bea = register("Bea")
    assert check(bea, "ana_nueva") == {"nick": "ana_nueva", "status": "free", "suggestions": []}
    taken = check(bea, "@Ana")  # the @ and capitals do not matter, as when saving
    assert taken["nick"] == "ana" and taken["status"] == "taken"
    assert taken["suggestions"][0] == "ana_gz" and len(taken["suggestions"]) == 3
    assert all(check(bea, s)["status"] == "free" for s in taken["suggestions"])
    assert check(ana, "ana")["status"] == "yours"


def test_format_and_reserved(register):
    c = register("Cris")
    assert check(c, "ab")["status"] == "bad_format"
    assert check(c, "con espacio")["status"] == "bad_format"
    assert check(c, "x" * 21)["status"] == "bad_format"
    reserved = check(c, "soporte")
    assert reserved["status"] == "reserved" and "soporte_gz" in reserved["suggestions"]
    assert check(c, "admin_ana") == {"nick": "admin_ana", "status": "reserved", "suggestions": []}


def test_while_registering_without_a_session_and_limited(app, register):
    ana = register("Ana")
    ana.patch(f"{API}/me", json={"username": "ana"})
    visitor = make_client(app)
    assert check(visitor, "ana")["status"] == "taken"  # no "yours" without a session
    for _ in range(19):
        visitor.get(f"{API}/users/nick-available", params={"nick": "zzz"})
    r = visitor.get(f"{API}/users/nick-available", params={"nick": "zzz"})
    assert r.status_code == 429
