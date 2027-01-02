"""Admin panel (issue #33): only admins see anything; actions are logged."""

from sqlalchemy import select

from ptaspoly_api.models import SecurityEvent, User

from .conftest import API, PASSWORD, make_client
from .test_friends import _befriend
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


def test_accounts_by_pages_filters_and_nick(register, db):
    admin = register("Admin", admin=True)
    for name in ("Uxia", "Brais", "Noa_1", "Noax1"):
        register(name)
    get = lambda **p: admin.get(f"{API}/admin/accounts", params=p).json()  # noqa: E731
    page = get(limit=2)
    assert [u["display_name"] for u in page["users"]] == ["Noax1", "Noa_1"] and page["more"]
    assert page["counts"]["all"] == 5
    assert all(u["last_seen_at"] for u in page["users"])  # creating the account is coming in
    rest = get(limit=2, offset=4)
    assert [u["display_name"] for u in rest["users"]] == ["Admin"] and not rest["more"]
    # by nick, and «_» is a letter like any other, not «anything»
    nick = next(u["username"] for u in get(q="Uxia")["users"])
    assert [u["display_name"] for u in get(q=f"@{nick}")["users"]] == ["Uxia"]
    assert [u["display_name"] for u in get(q="Noa_1")["users"]] == ["Noa_1"]
    uid = next(u["id"] for u in get(q="Brais")["users"])
    admin.post(f"{API}/admin/users/{uid}/disable")
    off = get(filter="disabled")
    assert [u["display_name"] for u in off["users"]] == ["Brais"] and off["counts"]["disabled"] == 1
    assert get(filter="whatever").get("detail")
    # what an app opened before the update still asks for
    assert isinstance(admin.get(f"{API}/admin/users").json(), list)


def test_confirm_an_address_by_hand(register, db):
    admin = register("Admin", admin=True)
    ana = register("Ana")
    waiting = admin.get(f"{API}/admin/accounts", params={"filter": "unconfirmed", "q": "Ana"}).json()["users"]
    assert len(waiting) == 1 and not waiting[0]["verified"]
    path = f"{API}/admin/users/{waiting[0]['id']}/confirm-email"
    assert ana.post(path).status_code == 403
    assert admin.post(path).status_code == 204
    assert admin.post(path).status_code == 204  # twice does nothing more
    me = ana.get(f"{API}/me").json()
    assert me["email_verified"] and me["verify_by"] is None
    db.rollback()
    assert db.scalar(select(User.email_verified_at).where(User.display_name == "Ana")) is not None
    assert [e.detail is not None for e in db.scalars(
        select(SecurityEvent).where(SecurityEvent.kind == "admin_confirmed_email"))] == [True]
    assert admin.post(f"{API}/admin/users/999999/confirm-email").status_code == 404


def test_cancel_an_invitation(app, register):
    admin = register("Admin", admin=True)
    code = admin.post(f"{API}/invitations", json={"max_uses": 5}).json()["code"]
    assert make_client(app).get(f"{API}/invitations/{code}").status_code == 200
    assert register("Ana").delete(f"{API}/admin/invitations/{code}").status_code == 403
    assert admin.delete(f"{API}/admin/invitations/{code}").status_code == 204
    assert make_client(app).get(f"{API}/invitations/{code}").status_code == 404
    assert code in [i["code"] for i in admin.get(f"{API}/admin/invitations").json()]
    assert admin.delete(f"{API}/admin/invitations/NOPE").status_code == 404


def test_mark_somebody_as_of_the_house(register, db):
    admin, ana, bea = register("Admin", admin=True), register("Ana"), register("Bea")
    _befriend(ana, bea)
    uid = ana.get(f"{API}/me").json()["id"]

    def row():
        return admin.get(f"{API}/admin/accounts", params={"q": "ana@"}).json()["users"][0]

    def seen():
        return [c.get(f"{API}{path}").json()["person"]["house"] for c, path in ((bea, f"/friends/{uid}/profile"), (ana, "/me/profile"))]

    path = f"{API}/admin/users/{uid}/house"
    assert ana.put(path, json={"on": True}).status_code == 403
    assert not row()["house"] and seen() == [False, False]
    for _ in range(2):  # twice does nothing more
        assert admin.put(path, json={"on": True}).status_code == 204
    assert row()["house"] and seen() == [True, True]
    me = ana.get(f"{API}/me").json()
    assert me["house"] and me["house_shown"]
    # she keeps it to herself: it is still hers, and giving it again does not show it
    me = ana.patch(f"{API}/me", json={"house_shown": False}).json()
    assert me["house"] and not me["house_shown"] and seen() == [False, False]
    admin.put(path, json={"on": False})
    admin.put(path, json={"on": True})
    assert seen() == [False, False]
    assert ana.patch(f"{API}/me", json={"house_shown": True}).json()["house_shown"] and seen() == [True, True]
    # nobody gives it to themselves
    assert bea.patch(f"{API}/me", json={"house": True, "house_shown": True}).json()["house"] is False
    admin.put(path, json={"on": False})
    assert seen() == [False, False] and not ana.get(f"{API}/me").json()["house"]
    db.rollback()
    kinds = list(db.scalars(select(SecurityEvent.kind).where(SecurityEvent.kind.like("admin_house%")).order_by(SecurityEvent.id)))
    assert kinds == ["admin_house_on", "admin_house_off", "admin_house_on", "admin_house_off"]
    assert admin.put(f"{API}/admin/users/999999/house", json={"on": True}).status_code == 404
