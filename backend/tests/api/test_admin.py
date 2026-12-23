"""Admin panel (issue #33): only admins see anything; actions are logged."""

from sqlalchemy import select

from ptaspoly_api.models import SecurityEvent

from .conftest import API, PASSWORD, make_client
from .test_games import setup_game


def test_non_admins_see_nothing(register):
    c = register("Normal")
    for path in ("/admin/overview", "/admin/users", "/admin/invitations"):
        assert c.get(f"{API}{path}").status_code == 403
    assert c.post(f"{API}/admin/users/1/disable").status_code == 403
    assert make_client(c.app).get(f"{API}/admin/overview").status_code == 401


def test_overview_counts(register):
    admin = register("Admin", admin=True)
    setup_game(register)
    data = admin.get(f"{API}/admin/overview").json()
    assert data["users"]["total"] == 4 and data["games"]["active"] == 1
    assert set(data["worker"]) == {"overdue_turns", "stuck_notifications", "last_notification_sent_at"}
    assert data["version"] and data["stuck_games"] == {"count": 0, "first": None}


def test_search_users(register):
    admin = register("Admin", admin=True)
    register("Rosalía")
    rows = admin.get(f"{API}/admin/users", params={"q": "rosal"}).json()
    assert [r["display_name"] for r in rows] == ["Rosalía"]
    assert "email" in rows[0] and rows[0]["games"] == 0


def test_disable_and_enable_an_account(app, register, db):
    admin = register("Admin", admin=True)
    user = register("Troll")
    uid = next(r["id"] for r in admin.get(f"{API}/admin/users").json() if r["display_name"] == "Troll")
    assert admin.post(f"{API}/admin/users/{uid}/disable").status_code == 204
    assert user.get(f"{API}/me").status_code == 401  # sessions closed
    again = make_client(app)
    assert again.post(f"{API}/auth/login", json={"email": "troll@example.com", "password": PASSWORD}).status_code == 401
    assert admin.post(f"{API}/admin/users/{uid}/enable").status_code == 204
    assert again.post(f"{API}/auth/login", json={"email": "troll@example.com", "password": PASSWORD}).status_code == 200
    db.rollback()
    kinds = set(db.scalars(select(SecurityEvent.kind)))
    assert {"admin_disabled_user", "admin_enabled_user"} <= kinds


def test_admins_cannot_be_disabled(register):
    admin = register("Admin", admin=True)
    register("Otra", admin=True)
    rows = admin.get(f"{API}/admin/users").json()
    for r in rows:
        assert admin.post(f"{API}/admin/users/{r['id']}/disable").status_code == 400


def test_invitations_list(register):
    admin = register("Admin", admin=True)
    admin.post(f"{API}/invitations", json={"max_uses": 20, "expires_days": 30})
    rows = admin.get(f"{API}/admin/invitations").json()
    assert rows and rows[0]["max_uses"] == 20 and rows[0]["created_by"] == "Admin"
