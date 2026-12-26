"""Moderation (#130): reports, the administration's queue, hidden messages and what a block hides."""

import typing
from datetime import timedelta

from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import REPORT_REASONS, GameMessage, Notification, Report, SecurityEvent, User
from ptaspoly_api.routers.admin import ResolveIn
from ptaspoly_api.routers.reports import ReportIn
from ptaspoly_api.services import reports as reports_svc
from ptaspoly_api.services import retention

from .conftest import API, PASSWORD
from .test_games import setup_game


def _me(c):
    return c.get(f"{API}/me").json()


def _say(c, gid, text):
    r = c.post(f"{API}/games/{gid}/messages", json={"text": text})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _report(c, kind, target, reason="insultos", **extra):
    return c.post(f"{API}/reports", json={"kind": kind, "id": target, "reason": reason, **extra})


def _wall(c, gid):
    return c.get(f"{API}/games/{gid}/messages").json()


def _kinds(db):
    db.rollback()
    return [e.kind for e in db.scalars(select(SecurityEvent).order_by(SecurityEvent.id))]


def test_the_closed_lists_match():
    assert typing.get_args(ReportIn.model_fields["reason"].annotation) == REPORT_REASONS
    assert typing.get_args(ResolveIn.model_fields["action"].annotation) == reports_svc.ACTIONS


def test_report_a_message_reaches_the_admins_and_not_the_author(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, c), _ = setup_game(register)
    mid = _say(a, gid, "eres un paquete")
    db.rollback()
    before = db.scalars(select(Notification.id).where(Notification.user_id == _me(a)["id"])).all()
    r = _report(b, "wall_message", mid, details="  me insulta desde el principio  ")
    assert r.status_code == 201, r.text
    # the same report again while open changes nothing
    assert _report(b, "wall_message", mid).json()["id"] == r.json()["id"]
    db.rollback()
    (row,) = db.scalars(select(Report)).all()
    assert row.excerpt == "eres un paquete" and row.details == "me insulta desde el principio"
    assert row.target_user_id == _me(a)["id"] and row.status == "open"
    notes = db.scalars(select(Notification).where(Notification.kind == "reports")).all()
    assert [(n.user_id, n.payload) for n in notes] == [(_me(admin)["id"], {"channel": c}) for c in ("push", "email")]
    # Ana is not told anything
    assert db.scalars(select(Notification.id).where(Notification.user_id == _me(a)["id"])).all() == before
    data = admin.get(f"{API}/admin/reports").json()
    assert data["counts"] == {"open": 1, "resolved": 0, "dismissed": 0}
    (rep,) = data["reports"]
    assert rep["reporter"]["name"] == "Bea" and rep["reported"]["name"] == "Ana"
    assert rep["message"]["text"] == "eres un paquete" and rep["message"]["game_id"] == gid
    assert rep["message"]["author"] == "Ana" and not rep["message"]["hidden"]
    assert admin.get(f"{API}/admin/overview").json()["reports"] == {"open": 1}
    # the author deletes it afterwards: the administration still reads what was reported
    assert a.delete(f"{API}/games/{gid}/messages/{mid}").status_code == 204
    rep = admin.get(f"{API}/admin/reports").json()["reports"][0]
    assert rep["message"]["text"] == "eres un paquete" and rep["message"]["deleted"]
    assert c  # Cris only watches


def test_admin_notice_opens_the_reports_tab(register, db):
    from ptaspoly_api.notifications.dispatcher import Dispatcher

    admin = register("Admin", admin=True)
    gid, (a, b, _), _ = setup_game(register)
    _report(b, "wall_message", _say(a, gid, "spam spam"), reason="spam")
    db.rollback()
    note = db.scalar(select(Notification).where(Notification.kind == "reports"))
    assert note.user_id == _me(admin)["id"]
    msg = Dispatcher().build_message(note, db.get(User, note.user_id))
    assert msg.url.endswith("/admin?tab=reports") and msg.body == "Denuncias sin revisar en el panel: 1."


def test_only_what_you_can_read(register):
    gid, (a, b, _), _ = setup_game(register)
    outsider = register("Dora")
    mid = _say(a, gid, "hola")
    # a message of a game you do not play, or one that does not exist: not found
    assert _report(outsider, "wall_message", mid).status_code == 404
    assert _report(b, "wall_message", 99999).status_code == 404
    # your own message, or yourself
    assert _report(a, "wall_message", mid).json()["detail"]["code"] == "cannot_report_yourself"
    assert _report(a, "user", _me(a)["id"]).json()["detail"]["code"] == "cannot_report_yourself"
    # a person: only someone you met
    assert _report(outsider, "user", _me(a)["id"]).status_code == 404
    assert _report(b, "user", _me(a)["id"], reason="acoso").status_code == 201
    # closed lists and lengths
    assert _report(b, "user", _me(a)["id"], reason="me cae mal").status_code == 422
    assert _report(b, "user", _me(a)["id"], details="x" * 301).status_code == 422
    assert b.post(f"{API}/reports", json={"kind": "game", "id": 1, "reason": "spam"}).status_code == 422


def test_reports_are_rate_limited(register):
    _, (a, b, _), _ = setup_game(register)
    codes = [_report(b, "user", _me(a)["id"]).status_code for _ in range(reports_svc.PER_DAY + 1)]
    assert codes[:-1] == [201] * reports_svc.PER_DAY and codes[-1] == 429


def test_players_cannot_use_the_moderation_endpoints(register):
    gid, (a, b, _), _ = setup_game(register)
    mid = _say(a, gid, "hola")
    _report(b, "wall_message", mid)
    for method, path in (("get", "/admin/reports"), ("post", "/admin/reports/1/resolve"),
                         ("post", "/admin/reports/1/dismiss"), ("post", f"/admin/messages/{mid}/hide"),
                         ("post", f"/admin/messages/{mid}/unhide")):
        assert getattr(b, method)(f"{API}{path}").status_code == 403, path
    assert not _wall(a, gid)[0]["hidden"]


def test_admins_need_two_step_verification_for_the_queue(register, monkeypatch):
    from ptaspoly_api.services import two_factor

    admin = register("Admin", admin=True)
    monkeypatch.setattr(two_factor, "available", lambda: True)
    r = admin.get(f"{API}/admin/reports")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "two_factor_required"


def test_hidden_messages_disappear_for_everyone(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, c), _ = setup_game(register)
    mid = _say(a, gid, "algo feo")
    keep = _say(c, gid, "algo normal")
    _report(b, "wall_message", mid)
    _report(c, "wall_message", mid, reason="otro")
    assert b.get(f"{API}/games/{gid}").json()["unread_messages"] == 2
    assert admin.post(f"{API}/admin/messages/{mid}/hide").status_code == 204
    for who in (a, b, c):
        m = next(m for m in _wall(who, gid) if m["id"] == mid)
        assert m["hidden"] and m["deleted"] and m["text"] is None
    assert next(m for m in _wall(b, gid) if m["id"] == keep)["text"] == "algo normal"
    assert b.get(f"{API}/games/{gid}").json()["unread_messages"] == 1
    # both reports about it are resolved, and it cannot be reported any more
    data = admin.get(f"{API}/admin/reports", params={"status": "resolved"}).json()
    assert [r["action"] for r in data["reports"]] == ["message_hidden", "message_hidden"]
    assert data["reports"][0]["resolved_by"] == "Admin" and data["counts"]["open"] == 0
    assert _report(b, "wall_message", mid).status_code == 404
    db.rollback()
    msg = db.get(GameMessage, mid)
    assert msg.text == "algo feo" and msg.hidden_by == _me(admin)["id"]  # kept for the record
    # undo
    assert admin.post(f"{API}/admin/messages/{mid}/unhide").status_code == 204
    assert next(m for m in _wall(b, gid) if m["id"] == mid)["text"] == "algo feo"
    assert admin.post(f"{API}/admin/messages/99999/hide").status_code == 404
    assert _kinds(db)[-2:] == ["admin_hid_message", "admin_unhid_message"]


def test_resolve_and_dismiss_are_logged(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, c), _ = setup_game(register)
    first = _report(b, "user", _me(a)["id"], reason="acoso").json()["id"]
    second = _report(c, "wall_message", _say(a, gid, "hola")).json()["id"]
    r = admin.post(f"{API}/admin/reports/{first}/resolve", json={"action": "warned"})
    assert r.status_code == 200 and r.json()["status"] == "resolved" and r.json()["action"] == "warned"
    assert admin.post(f"{API}/admin/reports/{first}/dismiss").json()["detail"]["code"] == "report_closed"
    r = admin.post(f"{API}/admin/reports/{second}/dismiss")
    assert r.json()["status"] == "dismissed" and r.json()["action"] is None
    assert admin.post(f"{API}/admin/reports/{second}/resolve", json={"action": "nope"}).status_code == 422
    assert admin.post(f"{API}/admin/reports/999/resolve").status_code == 404
    everything = admin.get(f"{API}/admin/reports", params={"status": "all"}).json()
    assert [x["id"] for x in everything["reports"]] == [second, first]
    assert everything["counts"] == {"open": 0, "resolved": 1, "dismissed": 1}
    db.rollback()
    events = db.scalars(select(SecurityEvent).where(SecurityEvent.kind.like("admin_%report"))).all()
    assert [(e.kind, e.detail) for e in events] == [
        ("admin_resolved_report", f"report:{first}:warned"), ("admin_dismissed_report", f"report:{second}")]
    assert all(e.user_id == _me(admin)["id"] for e in events)


def test_disabling_an_account_resolves_its_reports(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, _), _ = setup_game(register)
    aid = _me(a)["id"]
    _report(b, "user", aid, reason="acoso")
    _report(b, "wall_message", _say(a, gid, "hola"))
    assert admin.post(f"{API}/admin/users/{aid}/disable").status_code == 204
    data = admin.get(f"{API}/admin/reports", params={"status": "resolved"}).json()
    assert {r["action"] for r in data["reports"]} == {"account_disabled"} and len(data["reports"]) == 2
    assert data["reports"][0]["reported"]["disabled"]
    db.rollback()
    event = db.scalar(select(SecurityEvent).where(SecurityEvent.kind == "admin_disabled_user"))
    assert event.user_id == aid and event.detail == f"by:{_me(admin)['id']}"


def test_a_block_hides_their_messages_only_for_you(register):
    gid, (a, b, c), _ = setup_game(register)
    _say(a, gid, "de Ana")
    _say(b, gid, "de Bea")
    assert b.post(f"{API}/friends/blocks", params={"user_id": _me(a)["id"]}).status_code == 201
    assert [m["text"] for m in _wall(b, gid)] == ["de Bea"]
    assert [m["text"] for m in _wall(c, gid)] == ["de Ana", "de Bea"]
    assert [m["text"] for m in _wall(a, gid)] == ["de Ana", "de Bea"]
    _say(a, gid, "otra de Ana")
    assert b.get(f"{API}/games/{gid}").json()["unread_messages"] == 0
    assert c.get(f"{API}/games/{gid}").json()["unread_messages"] == 3
    assert next(g for g in b.get(f"{API}/games").json() if g["id"] == gid)["unread_messages"] == 0
    # Bea can still report what she saw before blocking
    assert _report(b, "user", _me(a)["id"], reason="acoso").status_code == 201


def test_blocked_people_do_not_meet_in_public_rooms(register):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    room = a.post(f"{API}/games", json={"name": "Abierta", "public": True}).json()
    assert b.post(f"{API}/games/{room['id']}/join", json={}).status_code == 200
    # Ana blocks Bea (they met in the room): neither sees nor joins the other's public rooms
    assert a.post(f"{API}/friends/blocks", params={"user_id": _me(b)["id"]}).status_code == 201
    assert b.post(f"{API}/games/{room['id']}/leave").status_code == 204
    assert b.get(f"{API}/games/public").json()["games"] == []
    r = b.post(f"{API}/games/{room['id']}/join", json={})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "room_unavailable"
    theirs = b.post(f"{API}/games", json={"name": "De Bea", "public": True}).json()
    assert a.get(f"{API}/games/public").json()["games"] == []
    assert a.post(f"{API}/games/{theirs['id']}/join", json={}).json()["detail"]["code"] == "room_unavailable"
    # others are not affected
    assert {g["name"] for g in c.get(f"{API}/games/public").json()["games"]} == {"Abierta", "De Bea"}
    # a private room shared by link is still up to whoever shares it
    private = a.post(f"{API}/games", json={"name": "Privada"}).json()
    assert b.post(f"{API}/games/{private['id']}/join", json={}).status_code == 200


def test_wall_limits(register):
    gid, (a, _, _), _ = setup_game(register)
    r = a.post(f"{API}/games/{gid}/messages", json={"text": "x" * 1200})
    assert r.status_code == 201 and len(r.json()["text"]) == 500
    assert a.post(f"{API}/games/{gid}/messages", json={"text": "x" * 2001}).status_code == 422


def test_export_erasure_and_retention(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, _), _ = setup_game(register)
    _report(b, "wall_message", _say(a, gid, "feo"), details="por esto")
    _report(a, "user", _me(b)["id"], reason="spam")
    sent = b.get(f"{API}/me/export").json()["reports_sent"]
    assert sent == [{"kind": "wall_message", "reason": "insultos", "details": "por esto", "at": sent[0]["at"]}]
    # Ana deletes her account: the report about her keeps no text, hers stays unsigned
    assert a.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code in (200, 204)
    db.rollback()
    about, by = db.scalars(select(Report).order_by(Report.id)).all()
    assert about.target_user_id is None and about.excerpt is None
    assert by.reporter_id is None and by.target_user_id == _me(b)["id"]
    # closed reports go after the retention period; open ones stay
    admin.post(f"{API}/admin/reports/{about.id}/dismiss")
    db.rollback()
    db.execute(update(Report).where(Report.id == about.id).values(resolved_at=utcnow() - timedelta(days=400)))
    db.commit()
    assert retention.purge(db)["reports_closed"] == 1
    db.commit()
    assert [r.id for r in db.scalars(select(Report))] == [by.id]
