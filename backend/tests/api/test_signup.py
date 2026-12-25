"""Open registration and the days to confirm the address (v3)."""

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import AccessRequest, EmailToken, Notification, RateLimitHit, ServerSetting, User
from ptaspoly_api.routers import auth
from ptaspoly_api.services import accounts
from ptaspoly_api.settings import get_settings

from .conftest import API, PASSWORD, create_invite, make_client


@pytest.fixture
def smtp(monkeypatch):
    monkeypatch.setenv("PTASPOLY_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("PTASPOLY_OPEN_REGISTRATIONS_PER_DAY", "4")
    get_settings.cache_clear()
    yield get_settings()
    monkeypatch.undo()
    get_settings.cache_clear()


def sign_up(app, name="Ana", **over):
    c = make_client(app)
    return c, c.post(f"{API}/auth/register", json={
        "email": f"{name.lower()}@example.com", "password": PASSWORD, "display_name": name,
        "accept_legal": True, "adult": True, **over})


def overdue(db, email="ana@example.com"):
    db.execute(update(User).where(User.email == email).values(verify_by=utcnow() - timedelta(minutes=1)))
    db.commit()


def last_link(db, kind="verify_email"):
    db.rollback()  # a fresh snapshot
    note = db.scalars(select(Notification).where(Notification.kind == kind).order_by(Notification.id.desc())).first()
    return note.payload["link"].split("token=")[1], note.payload["email"]


def code_of(r):
    return r.json()["detail"]["code"]


def test_anybody_can_sign_up_and_play_at_once(app, smtp):
    c, r = sign_up(app)
    assert r.status_code == 201 and r.json()["game_id"] is None
    me = r.json()["user"]
    assert me["email_verified"] is False and me["must_verify"] is False and me["verify_by"] and not me["is_admin"]
    assert c.post(f"{API}/games", json={"name": "Os xoves"}).status_code == 201


def test_it_still_needs_the_age_the_terms_and_a_person(app, smtp, db):
    assert code_of(sign_up(app, adult=False)[1]) == "adult_required"
    assert code_of(sign_up(app, accept_legal=False)[1]) == "legal_not_accepted"
    assert code_of(sign_up(app, website="http://spam.example")[1]) == "signup_failed"
    assert db.scalar(select(User)) is None


def test_a_wrong_code_is_not_the_open_door(app, smtp):
    assert code_of(sign_up(app, code="NOPE1234")[1]) == "invalid_invitation"


def test_the_daily_cap_stops_a_flood_but_not_an_invitation(app, smtp):
    for i in range(4):
        assert sign_up(app, f"P{i}")[1].status_code == 201
    r = sign_up(app, "Tarde")[1]
    assert r.status_code == 403 and code_of(r) == "registration_full"
    assert sign_up(app, "Tarde", code=create_invite())[1].status_code == 201


def test_one_connection_cannot_open_many(app, smtp, db, monkeypatch):
    monkeypatch.setattr(auth, "OPEN_PER_IP", 2)
    assert sign_up(app, "A1", email="mal")[1].status_code == 422
    assert sign_up(app, "Aa", password="corta")[1].status_code == 400  # what fails does not count
    assert sign_up(app, "Aa")[1].status_code == 201
    assert sign_up(app, "Bb")[1].status_code == 201
    assert sign_up(app, "Cc")[1].status_code == 429
    assert len(db.scalars(select(RateLimitHit).where(RateLimitHit.bucket.like("register-open:%"))).all()) == 2


def test_the_administration_closes_and_opens_the_door(app, register, client, db):
    admin = register("Admin", admin=True)
    assert client.get(f"{API}/public/registration").json() == {"open": True}
    r = admin.put(f"{API}/admin/registration", json={"open": False})
    assert r.json()["open"] is False and r.json()["today"] == 1 and r.json()["per_day"] == 200
    assert client.get(f"{API}/public/registration").json() == {"open": False}
    refused = sign_up(app)[1]
    assert refused.status_code == 403 and code_of(refused) == "registration_closed"
    assert sign_up(app, code=create_invite())[1].status_code == 201  # invitations go on
    assert admin.put(f"{API}/admin/registration", json={"open": True}).json()["open"] is True
    assert sign_up(app, "Bea")[1].status_code == 201
    assert len(db.scalars(select(ServerSetting)).all()) == 1


def test_only_the_administration_touches_the_door(register):
    bea = register("Bea")
    assert bea.get(f"{API}/admin/registration").status_code == 403
    assert bea.put(f"{API}/admin/registration", json={"open": False}).status_code == 403


def test_after_the_days_only_what_is_needed_to_confirm(app, smtp, db):
    c, _ = sign_up(app)
    c.post(f"{API}/games", json={"name": "Os xoves"})
    overdue(db)
    for method, path, body in (
        ("get", "/games", None), ("post", "/games", {"name": "Outra"}), ("get", "/me/profile", None),
        ("get", "/friends", None), ("patch", "/me", {"display_name": "Eva"}), ("post", "/invitations", {}),
        ("get", "/me/notifications", None),
    ):
        r = c.request(method, f"{API}{path}", json=body)
        assert r.status_code == 403 and code_of(r) == "email_unconfirmed", path
    me = c.get(f"{API}/me").json()
    assert me["must_verify"] is True
    assert c.get(f"{API}/me/export").status_code == 200
    assert c.post(f"{API}/me/resend-verification").status_code == 202
    token, _ = last_link(db)
    assert make_client(app).post(f"{API}/auth/verify-email", json={"token": token}).status_code == 200
    me = c.get(f"{API}/me").json()
    assert me["must_verify"] is False and me["verify_by"] is None and me["email_verified"] is True
    assert c.get(f"{API}/games").status_code == 200


def test_signing_out_and_deleting_the_account_are_always_possible(app, smtp, db):
    c, _ = sign_up(app)
    d, _ = sign_up(app, "Bea")
    overdue(db)
    overdue(db, "bea@example.com")
    assert c.post(f"{API}/auth/logout").status_code == 204
    r = d.request("delete", f"{API}/me", json={"password": PASSWORD})
    assert r.status_code == 204


def test_a_mistyped_address_is_corrected_at_once(app, smtp, db):
    c, _ = sign_up(app, email="ana@exmaple.com")
    old, _ = last_link(db)
    overdue(db, "ana@exmaple.com")
    assert code_of(c.put(f"{API}/me/email", json={"new_email": "ana@example.com", "current_password": "no"})) == "wrong_password"
    assert c.put(f"{API}/me/email", json={"new_email": "Ana@example.com", "current_password": PASSWORD}).status_code == 202
    assert c.get(f"{API}/me").json()["email"] == "ana@example.com"
    # the link that went to somebody else's inbox confirms nothing
    assert code_of(c.post(f"{API}/auth/verify-email", json={"token": old})) == "invalid_token"
    new, to = last_link(db)
    assert to == "ana@example.com"
    assert c.post(f"{API}/auth/verify-email", json={"token": new}).status_code == 200
    assert c.get(f"{API}/games").status_code == 200


def test_a_confirmed_address_still_changes_only_from_the_new_inbox(app, smtp, db):
    c, _ = sign_up(app)
    c.post(f"{API}/auth/verify-email", json={"token": last_link(db)[0]})
    c.put(f"{API}/me/email", json={"new_email": "nova@example.com", "current_password": PASSWORD})
    assert c.get(f"{API}/me").json()["email"] == "ana@example.com"
    c.post(f"{API}/auth/verify-email", json={"token": last_link(db, "change_email")[0]})
    assert c.get(f"{API}/me").json()["email"] == "nova@example.com"


def test_a_new_password_from_the_inbox_confirms_the_address_too(app, smtp, db):
    c, _ = sign_up(app)
    overdue(db)
    c.post(f"{API}/auth/forgot-password", json={"email": "ana@example.com"})
    r = c.post(f"{API}/auth/reset-password", json={"token": last_link(db, "password_reset")[0], "password": "outra-contrasinal-longa"})
    assert r.json()["user"]["must_verify"] is False
    assert c.get(f"{API}/games").status_code == 200


def test_the_link_lasts_a_week(app, smtp, db):
    sign_up(app)
    row = db.scalar(select(EmailToken).where(EmailToken.purpose == "verify"))
    assert row.expires_at - row.created_at == timedelta(days=7) == accounts.TOKEN_LIFETIMES["verify"]


def test_without_email_on_the_server_nobody_is_stopped(app, db):
    c, r = sign_up(app)
    assert r.json()["user"]["verify_by"] is None
    overdue(db)
    assert c.get(f"{API}/games").status_code == 200 and c.get(f"{API}/me").json()["must_verify"] is False


def test_an_administrator_is_never_left_out(register, smtp, db):
    admin = register("Ana", admin=True)
    overdue(db)
    assert admin.get(f"{API}/games").status_code == 200


def test_the_accounts_of_before_have_no_date_until_the_update_gives_them_one(app, smtp, db):
    c, _ = sign_up(app)
    db.execute(update(User).values(verify_by=None))
    db.commit()
    assert c.get(f"{API}/games").status_code == 200


def test_pictures_wait_for_the_address(app, smtp, db):
    c, _ = sign_up(app)
    gid = c.post(f"{API}/games", json={"name": "Os xoves"}).json()["id"]
    r = c.post(f"{API}/games/{gid}/messages", json={"text": "", "image": "aGk="})
    assert r.status_code == 403 and code_of(r) == "confirm_for_images"
    assert c.post(f"{API}/games/{gid}/messages", json={"text": "Boas"}).status_code == 201


def test_confirming_takes_you_off_the_waiting_list(app, smtp, db):
    db.add(AccessRequest(email="ana@example.com", display_name="Ana", status="pending"))
    db.commit()
    c, _ = sign_up(app)
    db.rollback()
    assert db.scalar(select(AccessRequest)) is not None  # typing an address proves nothing
    c.post(f"{API}/auth/verify-email", json={"token": last_link(db)[0]})
    db.rollback()
    assert db.scalar(select(AccessRequest)) is None
