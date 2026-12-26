from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import delete, select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import EmailToken, Notification, SecurityEvent, User, UserSession
from ptaspoly_api.security import new_token, token_hash

from .conftest import API, PASSWORD, create_invite, make_client


def test_register_requires_valid_invitation(client):
    r = client.post(f"{API}/auth/register", json={
        "code": "NOPE1234", "email": "a@example.com", "password": PASSWORD,
        "display_name": "A", "accept_legal": True, "adult": True})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "invalid_invitation"


def test_register_requires_legal_acceptance(client):
    code = create_invite()
    r = client.post(f"{API}/auth/register", json={
        "code": code, "email": "a@example.com", "password": PASSWORD,
        "display_name": "A", "accept_legal": False})
    assert r.json()["detail"]["code"] == "legal_not_accepted"


def test_weak_password_rejected(client):
    code = create_invite()
    for pwd, err in (("corta", "password_too_short"), ("1234567890", "password_too_common")):
        r = client.post(f"{API}/auth/register", json={
            "code": code, "email": "a@example.com", "password": pwd, "display_name": "A", "accept_legal": True, "adult": True})
        assert r.json()["detail"]["code"] == err


def test_register_login_logout(app, client, db):
    code = create_invite()
    r = client.post(f"{API}/auth/register", json={
        "code": code, "email": "Lyn@Example.com", "password": PASSWORD, "display_name": "Lyn",
        "locale": "gl", "accept_legal": True, "adult": True})
    assert r.status_code == 201
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie and "Path=/api" in cookie
    me = client.get(f"{API}/me").json()
    assert me["email"] == "lyn@example.com" and me["locale"] == "gl" and me["legal_pending"] == []
    assert not me["email_verified"]
    # invitation used up
    r2 = make_client(app).post(f"{API}/auth/register", json={
        "code": code, "email": "b@example.com", "password": PASSWORD, "display_name": "B", "accept_legal": True, "adult": True})
    assert r2.json()["detail"]["code"] == "invalid_invitation"
    # verification e-mail queued
    assert db.scalar(select(Notification).where(Notification.kind == "verify_email"))
    # logout
    assert client.post(f"{API}/auth/logout").status_code == 204
    assert client.get(f"{API}/me").status_code == 401
    # login
    other = make_client(app)
    assert other.post(f"{API}/auth/login", json={"email": "lyn@example.com", "password": "mal"}).status_code == 401
    r = other.post(f"{API}/auth/login", json={"email": "lyn@example.com", "password": PASSWORD})
    assert r.status_code == 200
    assert other.get(f"{API}/me").status_code == 200
    db.rollback()  # fresh snapshot (REPEATABLE READ on MariaDB)
    kinds = {e.kind for e in db.scalars(select(SecurityEvent))}
    assert {"registered", "login", "login_failed"} <= kinds
    # stored token is a hash, never the cookie value
    token = other.cookies.get("ptaspoly_session")
    assert token and not db.scalar(select(UserSession).where(UserSession.token_hash == token))


def test_login_rate_limited(register, app):
    register("Ana")
    c = make_client(app)
    codes = [c.post(f"{API}/auth/login", json={"email": "ana@example.com", "password": "x"}).status_code
             for _ in range(12)]
    assert 429 in codes


def test_csrf_header_required(register):
    c = register("Ana")
    c.headers.pop("X-Requested-With")
    r = c.patch(f"{API}/me", json={"display_name": "Hack"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "csrf_header_missing"
    r = c.patch(f"{API}/me", json={"display_name": "Hack"},
                headers={"X-Requested-With": "ptaspoly", "Origin": "https://evil.example"})
    assert r.json()["detail"]["code"] == "csrf_bad_origin"


def test_security_headers(client):
    r = client.get(f"{API}/healthz")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def _token_from_link(db, kind):
    note = db.scalars(select(Notification).where(Notification.kind == kind).order_by(Notification.id.desc())).first()
    return note.payload["link"].split("token=")[1]


def test_verify_email(register, db):
    c = register("Ana")
    token = _token_from_link(db, "verify_email")
    assert c.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 200
    assert c.get(f"{API}/me").json()["email_verified"]
    assert c.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 400  # one use


def test_password_reset_revokes_sessions(register, app, db):
    c = register("Ana")
    anon = make_client(app)
    assert anon.post(f"{API}/auth/forgot-password", json={"email": "ana@example.com"}).status_code == 202
    assert anon.post(f"{API}/auth/forgot-password", json={"email": "nadie@example.com"}).status_code == 202
    token = _token_from_link(db, "password_reset")
    r = anon.post(f"{API}/auth/reset-password", json={"token": token, "password": "otra-contraseña-nueva"})
    assert r.status_code == 200
    assert c.get(f"{API}/me").status_code == 401  # old session revoked
    assert anon.get(f"{API}/me").status_code == 200


def test_several_people_changing_their_password_at_once(register, app, db):
    """All signed out, so their sessions share the same gap in the index: nobody gets an error."""
    people = [register(f"Persoa{i}") for i in range(4)]
    at_once = 1 if db.get_bind().dialect.name == "sqlite" else len(people)  # one connection at a time there

    def reset(token):
        r = make_client(app).post(f"{API}/auth/reset-password", json={"token": token, "password": "outra-contrasinal-longa"})
        return r.status_code

    with ThreadPoolExecutor(at_once) as pool:
        for _ in range(5):  # the clash needs some luck
            db.execute(delete(UserSession))
            tokens = [new_token() for _ in people]
            for user_id, token in zip(db.scalars(select(User.id)), tokens, strict=True):
                db.add(EmailToken(user_id=user_id, purpose="reset", token_hash=token_hash(token),
                                  expires_at=utcnow() + timedelta(hours=1)))
            db.commit()
            assert list(pool.map(reset, tokens)) == [200] * len(people)
            assert len(db.scalars(select(UserSession)).all()) == len(people)
            db.commit()


def test_change_password_requires_current(register):
    c = register("Ana")
    r = c.put(f"{API}/me/password", json={"current_password": "mal", "new_password": "nueva-contraseña-1"})
    assert r.status_code == 403
    r = c.put(f"{API}/me/password", json={"current_password": PASSWORD, "new_password": "nueva-contraseña-1"})
    assert r.status_code == 200
    assert c.get(f"{API}/me").status_code == 200  # rotated cookie still works


def test_sessions_list_and_revoke(register, app):
    c = register("Ana")
    other = make_client(app)
    other.post(f"{API}/auth/login", json={"email": "ana@example.com", "password": PASSWORD})
    sessions = c.get(f"{API}/me/sessions").json()
    assert len(sessions) == 2
    other_id = next(s["id"] for s in sessions if not s["current"])
    assert c.delete(f"{API}/me/sessions/{other_id}").status_code == 204
    assert other.get(f"{API}/me").status_code == 401


def test_invitation_flow(register, app):
    c = register("Ana")
    inv = c.post(f"{API}/invitations", json={"max_uses": 2}).json()
    assert inv["link"].endswith(f"/invite/{inv['code']}")
    anon = make_client(app)
    info = anon.get(f"{API}/invitations/{inv['code']}").json()
    assert info["invited_by"] == "Ana"
    r = anon.post(f"{API}/auth/register", json={
        "code": inv["code"].lower(), "email": "b@example.com", "password": PASSWORD,
        "display_name": "Bea", "accept_legal": True, "adult": True})
    assert r.status_code == 201


def test_an_invitation_takes_whoever_is_signed_in_to_the_room(register, app):
    c = register("Ana")
    gid = c.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    code = c.post(f"{API}/invitations", json={"game_id": gid}).json()["code"]
    # without a session the room has a name and no address
    assert make_client(app).get(f"{API}/invitations/{code}").json()["game_id"] is None
    assert register("Bea").get(f"{API}/invitations/{code}").json()["game_id"] == gid


@pytest.mark.parametrize("bad", ["//evil.example", "https://evil.example", "/\\evil.example", "/games/x\n", "/<b>"])
def test_the_link_for_a_new_password_only_goes_back_to_the_app(app, bad):
    r = make_client(app).post(f"{API}/auth/forgot-password", json={"email": "ana@example.com", "next": bad})
    assert r.status_code == 422


def test_ip_is_truncated(register, db):
    register("Ana")
    s = db.scalars(select(UserSession)).first()
    assert s.ip_prefix in ("testclient", "unknown") or s.ip_prefix.endswith(("/24", "/48"))


def test_emails_are_unique(register, app):
    register("Ana")
    c = make_client(app)
    r = c.post(f"{API}/auth/register", json={
        "code": create_invite(), "email": "ANA@example.com", "password": PASSWORD,
        "display_name": "Ana2", "accept_legal": True, "adult": True})
    assert r.status_code == 409


def test_email_token_stored_hashed(register, db):
    register("Ana")
    token = _token_from_link(db, "verify_email")
    assert not db.scalar(select(EmailToken).where(EmailToken.token_hash == token))
    assert db.scalar(select(User).where(User.email == "ana@example.com"))


def test_close_other_sessions_keeps_this_one(app, register):
    from .conftest import make_client

    phone = register("Nuria")
    laptop = make_client(app)
    assert laptop.post(f"{API}/auth/login", json={"email": "nuria@example.com", "password": PASSWORD}).status_code == 200
    assert len(phone.get(f"{API}/me/sessions").json()) == 2
    assert phone.post(f"{API}/me/sessions/close-others").status_code == 204
    assert phone.get(f"{API}/me").status_code == 200
    assert laptop.get(f"{API}/me").status_code == 401
    assert len(phone.get(f"{API}/me/sessions").json()) == 1
