"""Waiting list (#27): ask, confirm the address, an admin lets you in (or not), then register.

Also: 18 or older to register, and the API docs only on a local stack.
"""

from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.main import create_app
from ptaspoly_api.models import AccessRequest, Invitation, Notification, SecurityEvent, User
from ptaspoly_api.notifications.base import Delivery
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services import access, retention
from ptaspoly_api.settings import get_settings

from .conftest import API, PASSWORD, FakeNotifier, create_invite, make_client

ASK = {"email": "Uxia@Example.com", "display_name": "Uxía", "locale": "gl", "adult": True, "accept_privacy": True}


def _send(db, result=Delivery.OK):
    email = FakeNotifier("email", result)
    access.send_mails(db, email)
    return email


def _ask_and_confirm(client, db, **extra) -> int:
    assert client.post(f"{API}/access-requests", json={**ASK, **extra}).status_code == 202
    (_, msg), = _send(db).sent
    token = parse_qs(urlsplit(msg.url).query)["token"][0]
    assert client.post(f"{API}/access-requests/confirm", json={"token": token}).status_code == 200
    db.rollback()  # a fresh snapshot: MariaDB reads are repeatable within a transaction
    return db.scalar(select(AccessRequest.id).where(AccessRequest.email == (extra.get("email") or ASK["email"]).lower()))


def test_ask_sends_a_confirmation_in_the_chosen_language(client, db):
    r = client.post(f"{API}/access-requests", json=ASK)
    assert r.status_code == 202 and r.json() == {"ok": True}
    req = db.scalar(select(AccessRequest))
    assert req.email == "uxia@example.com" and req.status == "unconfirmed" and req.mail == "confirm"
    email = _send(db)
    (rcpt, msg), = email.sent
    assert rcpt.email == "uxia@example.com" and "/join/confirm?token=" in msg.url
    assert "Confirma o teu correo" in msg.subject  # Galician
    db.rollback()  # a fresh snapshot: MariaDB reads are repeatable within a transaction
    assert db.scalar(select(AccessRequest.mail)) is None  # sent: nothing more to send
    assert _send(db).sent == []


def test_adult_and_privacy_are_required(client):
    r = client.post(f"{API}/access-requests", json={**ASK, "adult": False})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "adult_required"
    r = client.post(f"{API}/access-requests", json={**ASK, "accept_privacy": False})
    assert r.json()["detail"]["code"] == "legal_not_accepted"


def test_bots_filling_the_hidden_field_get_the_same_answer_and_nothing_is_stored(client, db):
    r = client.post(f"{API}/access-requests", json={**ASK, "website": "http://spam.example"})
    assert r.status_code == 202
    assert db.scalar(select(AccessRequest)) is None


def test_the_answer_never_tells_who_is_here(client, register, db):
    register("Lyn")  # lyn@example.com has an account
    r = client.post(f"{API}/access-requests", json={**ASK, "email": "lyn@example.com"})
    assert r.status_code == 202 and r.json() == {"ok": True}
    assert db.scalar(select(AccessRequest)) is None and _send(db).sent == []
    # already waiting: same answer, no new e-mail
    _ask_and_confirm(client, db)
    other = make_client(client.app)
    assert other.post(f"{API}/access-requests", json=ASK).status_code == 202
    assert _send(db).sent == []


def test_asking_again_before_confirming_sends_a_fresh_link(client, db):
    client.post(f"{API}/access-requests", json=ASK)
    (_, first), = _send(db).sent
    client.post(f"{API}/access-requests", json={**ASK, "display_name": "Uxía P."})
    (_, second), = _send(db).sent
    assert first.url != second.url
    old = parse_qs(urlsplit(first.url).query)["token"][0]
    assert client.post(f"{API}/access-requests/confirm", json={"token": old}).status_code == 400
    db.rollback()  # a fresh snapshot: MariaDB reads are repeatable within a transaction
    assert db.scalar(select(AccessRequest.display_name)) == "Uxía P."


def test_rate_limits(client):
    for i in range(3):
        assert client.post(f"{API}/access-requests", json=ASK).status_code == 202, i
    assert client.post(f"{API}/access-requests", json=ASK).status_code == 429  # 3 a day per address
    assert client.post(f"{API}/access-requests", json={**ASK, "email": "x@example.com"}).status_code == 202
    assert client.post(f"{API}/access-requests", json={**ASK, "email": "y@example.com"}).status_code == 429  # 5/h per IP


def test_confirm_only_once_and_not_too_late(client, db):
    client.post(f"{API}/access-requests", json=ASK)
    (_, msg), = _send(db).sent
    token = parse_qs(urlsplit(msg.url).query)["token"][0]
    db.execute(update(AccessRequest).values(created_at=utcnow() - timedelta(days=8)))
    db.commit()
    r = client.post(f"{API}/access-requests/confirm", json={"token": token})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "invalid_token"


def test_admins_hear_about_it_together_when_they_arrive_together(client, register, db):
    register("Admin", admin=True)
    register("Normal")
    _ask_and_confirm(client, db)
    _ask_and_confirm(client, db, email="iria@example.com")
    notes = db.scalars(select(Notification).where(Notification.kind == "access_requests")).all()
    assert [n.payload["channel"] for n in notes] == ["push", "email"] * 2
    db.execute(update(User).values(email_verified_at=utcnow()))  # e-mail only goes to verified addresses
    db.commit()
    email = FakeNotifier("email")
    Dispatcher(notifiers={"email": email}).process_pending(db)
    msg = email.sent[-1][1]
    assert len([m for _, m in email.sent if m.tag == "access_requests"]) == 1  # the next one waits its turn
    assert msg.url.endswith("/admin?tab=requests") and "2" in msg.body


def test_only_admins_see_and_decide(client, register, db):
    normal = register("Normal")
    rid = _ask_and_confirm(client, db)
    assert normal.get(f"{API}/admin/access-requests").status_code == 403
    assert normal.post(f"{API}/admin/access-requests/{rid}/approve").status_code == 403
    assert client.post(f"{API}/admin/access-requests/{rid}/approve").status_code == 401


def test_unconfirmed_requests_are_invisible_to_admins(client, register, db):
    admin = register("Admin", admin=True)
    client.post(f"{API}/access-requests", json=ASK)
    assert admin.get(f"{API}/admin/access-requests").json() == {"pending": [], "decided": []}
    rid = db.scalar(select(AccessRequest.id))
    assert admin.post(f"{API}/admin/access-requests/{rid}/approve").status_code == 404
    assert admin.get(f"{API}/admin/overview").json()["access_requests"] == {"pending": 0}


def test_approve_sends_a_one_use_invitation_and_they_can_register(client, register, db):
    admin = register("Admin", admin=True)
    rid = _ask_and_confirm(client, db)
    assert admin.get(f"{API}/admin/overview").json()["access_requests"] == {"pending": 1}
    (row,) = admin.get(f"{API}/admin/access-requests").json()["pending"]
    assert row["display_name"] == "Uxía" and row["email"] == "uxia@example.com" and row["locale"] == "gl"
    r = admin.post(f"{API}/admin/access-requests/{rid}/approve")
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert admin.post(f"{API}/admin/access-requests/{rid}/approve").status_code == 409
    db.rollback()
    inv = db.scalar(select(Invitation).where(Invitation.id == db.scalar(
        select(AccessRequest.invitation_id).where(AccessRequest.id == rid))))
    assert inv.max_uses == 1 and not inv.grants_admin
    assert timedelta(days=13) < inv.expires_at - utcnow() <= timedelta(days=14)
    (rcpt, msg), = _send(db).sent
    assert rcpt.email == "uxia@example.com" and msg.url.endswith(f"/invite/{inv.code}")
    assert "Xa podes entrar" in msg.subject
    new = make_client(client.app)
    r = new.post(f"{API}/auth/register", json={
        "code": inv.code, "email": "uxia@example.com", "password": PASSWORD, "display_name": "Uxía",
        "locale": "gl", "accept_legal": True, "adult": True})
    assert r.status_code == 201, r.text
    data = admin.get(f"{API}/admin/access-requests").json()
    assert data["pending"] == [] and data["decided"][0]["registered"] is True
    assert db.scalar(select(SecurityEvent.kind).where(SecurityEvent.kind == "admin_approved_access"))


def test_decline_is_silent_and_can_be_undone(client, register, db):
    admin = register("Admin", admin=True)
    rid = _ask_and_confirm(client, db)
    r = admin.post(f"{API}/admin/access-requests/{rid}/decline")
    assert r.status_code == 200 and r.json()["status"] == "declined"
    assert _send(db).sent == []
    assert admin.post(f"{API}/admin/access-requests/{rid}/decline").status_code == 409
    # asking again after being declined changes nothing and tells nothing
    assert client.post(f"{API}/access-requests", json=ASK).status_code == 202
    assert _send(db).sent == []
    assert admin.post(f"{API}/admin/access-requests/{rid}/approve").status_code == 200
    assert len(_send(db).sent) == 1


def test_mail_retries_then_gives_up(client, db):
    client.post(f"{API}/access-requests", json=ASK)
    _send(db, Delivery.RETRY)
    db.rollback()  # a fresh snapshot: MariaDB reads are repeatable within a transaction
    req = db.scalar(select(AccessRequest))
    assert req.mail == "confirm" and req.mail_attempts == 1 and req.mail_next_at > utcnow()
    assert _send(db).sent == []  # not due yet
    for _ in range(6):
        db.execute(update(AccessRequest).values(mail_next_at=utcnow()))
        db.commit()
        _send(db, Delivery.RETRY)
    db.rollback()  # a fresh snapshot: MariaDB reads are repeatable within a transaction
    assert db.scalar(select(AccessRequest.mail)) is None


def test_retention(client, register, db):
    admin = register("Admin", admin=True)
    client.post(f"{API}/access-requests", json={**ASK, "email": "old@example.com"})
    _send(db)
    rid = _ask_and_confirm(client, db)
    admin.post(f"{API}/admin/access-requests/{rid}/decline")
    _ask_and_confirm(client, db, email="waiting@example.com")
    long_ago = utcnow() - timedelta(days=400)
    db.execute(update(AccessRequest).values(created_at=long_ago, confirmed_at=long_ago))
    db.execute(update(AccessRequest).where(AccessRequest.decided_at.is_not(None)).values(decided_at=long_ago))
    db.commit()
    done = retention.purge(db)
    db.commit()
    assert done["access_unconfirmed"] == 1 and done["access_decided"] == 1
    assert db.scalars(select(AccessRequest.email)).all() == ["waiting@example.com"]  # still waiting: kept


def test_register_requires_being_an_adult(client):
    code = create_invite()
    r = client.post(f"{API}/auth/register", json={
        "code": code, "email": "a@example.com", "password": PASSWORD, "display_name": "A", "accept_legal": True})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "adult_required"


def test_api_docs_only_on_a_local_stack(client, monkeypatch):
    assert client.get(f"{API}/docs").status_code == 404
    assert client.get(f"{API}/openapi.json").status_code == 404
    monkeypatch.setenv("PTASPOLY_PUBLIC_URL", "http://localhost:8080")
    get_settings.cache_clear()
    try:
        local = make_client(create_app())
        assert local.get(f"{API}/openapi.json").status_code == 200
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
