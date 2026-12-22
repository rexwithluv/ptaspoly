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
    assert data["version"]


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


def test_appearance_counts_only_totals(register, db):
    """Which themes are in use (#215): totals from the saved preferences, never who chose what."""
    from datetime import timedelta

    from ptaspoly_api.db import utcnow
    from ptaspoly_api.models import User

    admin = register("Admin", admin=True)  # never touched Settings
    ana = register("Ana")
    bea = register("Bea")
    register("Cris")  # never touched Settings either
    troll = register("Troll")
    ana.patch(f"{API}/me", json={"ui_prefs": {"theme": "burbuja", "dark": "dark", "text": "large", "contrast": True}})
    bea.patch(f"{API}/me", json={"ui_prefs": {"theme": "rua"}})
    troll.patch(f"{API}/me", json={"ui_prefs": {"theme": "duro"}})
    db.rollback()
    users = {u.display_name: u for u in db.scalars(select(User))}
    for u in users.values():
        u.last_seen_at = utcnow() - timedelta(days=2)
    users["Bea"].last_seen_at = utcnow() - timedelta(days=90)  # not in use lately
    users["Troll"].disabled_at = utcnow()  # disabled accounts are left out
    db.commit()

    assert bea.get(f"{API}/admin/appearance").status_code == 403
    data = admin.get(f"{API}/admin/appearance").json()
    assert data["accounts"] == {"all": 4, "active_30d": 3}
    assert data["untouched"] == {"all": 2, "active_30d": 2}
    assert data["theme"]["burbuja"] == {"all": 1, "active_30d": 1}
    assert data["theme"]["rua"] == {"all": 1, "active_30d": 0}
    assert data["theme"]["duro"] == {"all": 0, "active_30d": 0}
    assert data["theme"]["tradicional"] == {"all": 0, "active_30d": 0}  # the untouched are not counted as choosing it
    assert data["mode"]["dark"]["all"] == 1 and data["mode"]["auto"]["all"] == 1
    assert data["text"]["large"]["all"] == 1 and data["text"]["normal"]["all"] == 1
    assert data["contrast"] == {"all": 1, "active_30d": 1}
    assert set(data) == {"accounts", "untouched", "theme", "mode", "text", "contrast"}
    assert "Ana" not in str(data) and "ana@example.com" not in str(data)


def test_appearance_reads_old_and_odd_values(register, db):
    from ptaspoly_api.models import User

    admin = register("Admin", admin=True)
    register("Vieja")
    db.rollback()
    old = db.scalar(select(User).where(User.display_name == "Vieja"))
    old.ui_prefs = {"theme": "moderno", "dark": "sepia", "text": 3}  # a retired skin and values that never existed
    db.commit()
    data = admin.get(f"{API}/admin/appearance").json()
    assert data["theme"]["rua"]["all"] == 1
    assert data["mode"]["auto"]["all"] == 1 and data["text"]["normal"]["all"] == 1
