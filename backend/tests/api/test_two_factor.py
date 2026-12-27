"""Two-step verification (#129): off without a key; set up, sign in with a code or a recovery
code, switch off, and the administration's reset."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pyotp
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from ptaspoly_api.db import get_sessionmaker
from ptaspoly_api.models import Notification, RecoveryCode, SecurityEvent, User
from ptaspoly_api.services import two_factor as tf
from ptaspoly_api.settings import get_settings

from .conftest import API, PASSWORD, make_client


@pytest.fixture
def totp_key(monkeypatch):
    monkeypatch.setenv("PTASPOLY_TOTP_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def turn_on(client):
    setup = client.post(f"{API}/me/2fa/setup", json={"password": PASSWORD}).json()
    totp = pyotp.TOTP(setup["secret"])
    codes = client.post(f"{API}/me/2fa/enable", json={"code": totp.now()}).json()["recovery_codes"]
    return totp, codes


def login(app, email="ana@example.com"):
    c = make_client(app)
    return c, c.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})


def test_not_available_without_a_key(register):
    ana = register("Ana")
    assert ana.get(f"{API}/me/2fa").json() == {"available": False, "enabled": False, "recovery_left": 0}
    assert ana.post(f"{API}/me/2fa/setup", json={"password": PASSWORD}).status_code == 503


def test_set_up_needs_the_password_and_a_code(register, totp_key, db):
    ana = register("Ana")
    assert ana.post(f"{API}/me/2fa/setup", json={"password": "wrong"}).status_code == 403
    setup = ana.post(f"{API}/me/2fa/setup", json={"password": PASSWORD}).json()
    assert setup["uri"].startswith("otpauth://totp/")
    assert ana.post(f"{API}/me/2fa/enable", json={"code": "000000"}).json()["detail"]["code"] == "bad_code"
    codes = ana.post(f"{API}/me/2fa/enable", json={"code": pyotp.TOTP(setup["secret"]).now()}).json()["recovery_codes"]
    assert len(codes) == 10 and len(set(codes)) == 10
    status = ana.get(f"{API}/me/2fa").json()
    assert status["enabled"] and status["recovery_left"] == 10 and ana.get(f"{API}/me").json()["two_factor"]
    db.rollback()
    stored = db.scalar(select(User.totp_secret).where(User.display_name == "Ana"))
    assert setup["secret"] not in stored  # encrypted at rest


def test_sign_in_with_a_code_or_a_recovery_code(app, register, totp_key):
    ana = register("Ana")
    totp, codes = turn_on(ana)
    c, r = login(app)
    assert r.json()["two_factor"] is True and "user" not in r.json()
    assert c.get(f"{API}/me").status_code == 401  # no session after the password alone
    ticket = r.json()["ticket"]
    bad = c.post(f"{API}/auth/login/2fa", json={"ticket": ticket, "code": "123456"})
    assert bad.status_code == 401
    ok = c.post(f"{API}/auth/login/2fa", json={"ticket": ticket, "code": totp.now()})
    assert ok.status_code == 200 and c.get(f"{API}/me").status_code == 200
    # the ticket works once
    assert c.post(f"{API}/auth/login/2fa", json={"ticket": ticket, "code": totp.now()}).status_code == 401
    # a recovery code, once
    c2, r2 = login(app)
    done = c2.post(f"{API}/auth/login/2fa", json={"ticket": r2.json()["ticket"], "code": codes[0].upper()})
    assert done.status_code == 200 and done.json()["recovery_left"] == 9
    c3, r3 = login(app)
    assert c3.post(f"{API}/auth/login/2fa", json={"ticket": r3.json()["ticket"], "code": codes[0]}).status_code == 401


def test_switch_off(register, totp_key):
    ana = register("Ana")
    totp, codes = turn_on(ana)
    assert ana.post(f"{API}/me/2fa/disable", json={"password": PASSWORD, "code": "000000"}).status_code == 400
    assert ana.post(f"{API}/me/2fa/disable", json={"password": PASSWORD, "code": totp.now()}).status_code == 204
    assert ana.get(f"{API}/me/2fa").json()["enabled"] is False


def test_the_administration_can_reset_it(app, register, totp_key, db):
    admin = register("Admin", admin=True)
    turn_on(admin)
    ana = register("Ana")
    turn_on(ana)
    uid = next(r["id"] for r in admin.get(f"{API}/admin/users").json() if r["display_name"] == "Ana")
    assert ana.post(f"{API}/admin/users/{uid}/two-factor-reset").status_code == 403
    assert admin.post(f"{API}/admin/users/{uid}/two-factor-reset").status_code == 204
    c, r = login(app)
    assert "user" in r.json()  # back to the password alone
    db.rollback()
    kinds = set(db.scalars(select(SecurityEvent.kind)))
    assert {"two_factor_on", "admin_reset_two_factor"} <= kinds


def test_mandatory_for_the_administration(register, totp_key):
    admin = register("Admin", admin=True)
    me = admin.get(f"{API}/me").json()
    assert me["two_factor_available"] and me["two_factor_required"]
    r = admin.get(f"{API}/admin/overview")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "two_factor_required"
    # no admin-sized invitations either
    assert admin.post(f"{API}/invitations", json={"max_uses": 50}).status_code == 400
    turn_on(admin)
    assert admin.get(f"{API}/me").json()["two_factor_required"] is False
    assert admin.get(f"{API}/admin/overview").status_code == 200


def test_nothing_changes_for_the_administration_without_a_key(register):
    admin = register("Admin", admin=True)
    assert admin.get(f"{API}/me").json()["two_factor_required"] is False
    assert admin.get(f"{API}/admin/overview").status_code == 200


def test_the_command_line_switches_it_off(app, register, totp_key):
    """For a lost phone when nobody else administers (docs/DEPLOY.md)."""
    from ptaspoly_api import cli

    ana = register("Ana")
    turn_on(ana)
    assert cli.reset_two_factor("nobody@example.com") == 1
    assert cli.reset_two_factor("ANA@example.com") == 0
    _, r = login(app)
    assert "user" in r.json()


def test_a_new_password_from_the_inbox_does_not_skip_the_code(app, register, totp_key, db):
    """Whoever reads the inbox can change the password, but still needs the second step to get in."""
    ana = register("Ana")
    turn_on(ana)
    c = make_client(app)
    c.post(f"{API}/auth/forgot-password", json={"email": "ana@example.com", "next": "/games/abc"})
    link = db.scalars(select(Notification).where(Notification.kind == "password_reset")).one().payload["link"]
    assert link.endswith("&next=%2Fgames%2Fabc")
    r = c.post(f"{API}/auth/reset-password", json={"token": link.split("token=")[1].split("&")[0], "password": "outra-contrasinal-longa"})
    assert r.json() == {"two_factor": True}
    assert c.get(f"{API}/me").status_code == 401 and ana.get(f"{API}/me").status_code == 401
    r = c.post(f"{API}/auth/login", json={"email": "ana@example.com", "password": "outra-contrasinal-longa"})
    assert r.json()["two_factor"] is True and r.json()["ticket"]


def test_two_people_turning_it_on_at_the_same_moment(db, register):
    """Deleting codes that are not there locks the gap where the new ones go: the second one was refused (MariaDB)."""
    if db.get_bind().dialect.name == "sqlite":
        pytest.skip("one connection at a time there")
    register("Ana")
    register("Bea")
    with get_sessionmaker()() as a, get_sessionmaker()() as b:
        both = threading.Barrier(2, timeout=10)

        def turn_on(session, user_id):
            user = session.get(User, user_id)
            codes = tf.new_recovery_codes(session, user)
            both.wait()  # both past the delete, neither has saved
            session.commit()
            return len(codes)

        ids = list(db.scalars(select(User.id).order_by(User.id)))[-2:]
        db.commit()
        with ThreadPoolExecutor(2) as pool:
            assert list(pool.map(turn_on, (a, b), ids)) == [tf.RECOVERY_CODES] * 2
    assert len(list(db.scalars(select(RecoveryCode.id)))) == 2 * tf.RECOVERY_CODES
