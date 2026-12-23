"""Two people taking the same @nick or email at the same moment (#312): the check before saving sees
it free for both, and the unique key of the database stops the second one."""

import re

import pytest
from sqlalchemy import func, select

from ptaspoly_api.models import Invitation, User
from ptaspoly_api.routers import auth, me

from .conftest import API, PASSWORD, create_invite, make_client


def _post(app, code, email, **extra):
    return make_client(app).post(f"{API}/auth/register", json={
        "code": code, "email": email, "password": PASSWORD, "display_name": "Bea", "locale": "es",
        "accept_legal": True, "adult": True, **extra})


@pytest.fixture
def blind(monkeypatch):
    """The checks see what there was before the other account was saved."""
    monkeypatch.setattr(me, "free_nicks", lambda db, base, how_many, extra=(): ["bea", "bea2", "bea3"][:how_many])
    for module in (auth, me):
        monkeypatch.setattr(module, "username_taken", lambda *a: False)
    monkeypatch.setattr(auth, "_email_taken", lambda *a: False)


def test_same_name_gets_the_next_nick(app, register, blind, db):
    register("Bea")
    code = create_invite()
    r = _post(app, code, "otra@example.com")
    assert r.status_code == 201, r.text
    assert r.json()["user"]["username"] == "bea2"
    assert db.scalar(select(Invitation.uses).where(Invitation.code == code)) == 1


def test_no_suggestion_left(app, register, blind, db, monkeypatch):
    register("Bea")
    monkeypatch.setattr(me, "free_nicks", lambda *a: ["bea"])
    r = _post(app, create_invite(), "otra@example.com")
    assert r.status_code == 201 and re.fullmatch(r"bea\d{6}", r.json()["user"]["username"])


@pytest.mark.parametrize(("email", "extra", "code"), [
    ("otra@example.com", {"username": "bea"}, "username_taken"),
    ("bea@example.com", {}, "email_taken"),
])
def test_taken_meanwhile_saves_nothing(app, register, blind, db, email, extra, code):
    register("Bea")
    invite = create_invite()
    r = _post(app, invite, email, **extra)
    assert r.status_code == 409 and r.json()["detail"]["code"] == code
    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert db.scalar(select(Invitation.uses).where(Invitation.code == invite)) == 0
    db.commit()
    # and the same invitation is still good
    assert _post(app, invite, "otra@example.com", username="bea_vigo").status_code == 201


def test_changing_the_nick(app, register, blind):
    register("Bea")
    ana = register("Ana")
    r = ana.patch(f"{API}/me", json={"username": "bea"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "username_taken"
    assert ana.get(f"{API}/me").json()["username"] == "bea2"
