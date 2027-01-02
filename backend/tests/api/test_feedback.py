"""The mailbox (v3): what people tell the administration, its one answer and who gets to see what."""

import typing
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.exc import OperationalError

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Feedback, Notification, PushSubscription, SecurityEvent, User
from ptaspoly_api.notifications import dispatcher
from ptaspoly_api.notifications.base import Delivery
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services import feedback as svc
from ptaspoly_api.services import retention
from ptaspoly_api.settings import Settings

from .conftest import API, PASSWORD, FakeNotifier


def _send(c, text="Una idea", kind="idea"):
    return c.post(f"{API}/feedback", json={"kind": kind, "text": text})


def _mine(c):
    return c.get(f"{API}/feedback").json()["messages"]


def _me(c):
    return c.get(f"{API}/me").json()


def _box(c, status="open", **params):
    r = c.get(f"{API}/admin/feedback", params={"status": status, **params})
    assert r.status_code == 200, r.text
    return r.json()


def _answer(c, mid, text="¡Gracias!"):
    return c.post(f"{API}/admin/feedback/{mid}/reply", json={"text": text})


def _code(r):
    return r.status_code, r.json()["detail"]["code"]


def test_a_message_its_answer_and_the_mark_that_goes(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    r = _send(ana, "  Más casiñas  ")
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    assert r.json()["text"] == "Más casiñas" and r.json()["reply"] is None and r.json()["unread"] is False
    assert _me(ana)["feedback_replies"] == 0

    box = _box(admin)
    assert box["counts"] == {"open": 1, "answered": 0, "archived": 0} and box["more"] is False
    assert box["messages"][0]["from"]["name"] == "Ana" and box["messages"][0]["app_version"]
    assert admin.get(f"{API}/admin/overview").json()["feedback"] == {"open": 1}

    done = _answer(admin, mid, " Lo apuntamos ")
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "answered" and done.json()["replied_by"] == "Admin"
    (mine,) = _mine(ana)
    assert mine["reply"] == "Lo apuntamos" and mine["unread"] is True and mine["replied_at"]
    assert "Admin" not in str(mine)  # who answered is not told
    assert _me(ana)["feedback_replies"] == 1
    assert ana.post(f"{API}/feedback/read").status_code == 204
    assert _me(ana)["feedback_replies"] == 0 and _mine(ana)[0]["unread"] is False

    assert _code(_answer(admin, mid)) == (409, "feedback_answered")
    assert _code(admin.post(f"{API}/admin/feedback/{mid}/archive")) == (409, "feedback_answered")
    db.rollback()
    logged = db.execute(select(SecurityEvent.kind, SecurityEvent.detail).where(SecurityEvent.kind.like("admin_%feedback"))).all()
    assert [tuple(e) for e in logged] == [("admin_answered_feedback", f"feedback:{mid}")]


def test_archived_is_not_told_and_can_still_be_answered(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana).json()["id"]
    for _ in range(2):  # twice changes nothing
        assert admin.post(f"{API}/admin/feedback/{mid}/archive").json()["status"] == "archived"
    (mine,) = _mine(ana)
    assert "status" not in mine and mine["replied_at"] is None
    db.rollback()
    assert not db.scalars(select(Notification).where(Notification.kind == "feedback_reply")).all()
    assert _box(admin)["messages"] == [] and len(_box(admin, "archived")["messages"]) == 1
    assert _answer(admin, mid).json()["status"] == "answered"
    assert len(_box(admin, "answered")["messages"]) == len(_box(admin, "all")["messages"]) == 1


def test_each_person_only_sees_and_deletes_their_own(register, client):
    admin, ana, bea = register("Admin", admin=True), register("Ana"), register("Bea")
    mid = _send(ana, "Lo mío").json()["id"]
    assert _mine(bea) == []
    assert _code(bea.delete(f"{API}/feedback/{mid}")) == (404, "not_found")
    for method, path in (("get", ""), ("post", f"/{mid}/reply"), ("post", f"/{mid}/archive")):
        kw = {"json": {"text": "x"}} if path.endswith("reply") else {}
        assert getattr(bea, method)(f"{API}/admin/feedback{path}", **kw).status_code == 403
        assert getattr(client, method)(f"{API}/admin/feedback{path}", **kw).status_code == 401
    assert client.get(f"{API}/feedback").status_code == 401
    assert ana.delete(f"{API}/feedback/{mid}").status_code == 204
    assert _mine(ana) == [] and _box(admin, "all")["messages"] == []
    assert _code(_answer(admin, mid)) == (404, "not_found")  # deleted meanwhile


def test_what_is_not_accepted_and_ten_a_day(register):
    admin, ana = register("Admin", admin=True), register("Ana")
    assert _send(ana, "x" * (svc.MAX_TEXT + 1)).status_code == 422
    assert _send(ana, "hola", kind="otra").status_code == 422
    assert _code(_send(ana, "   ")) == (400, "message_empty")
    ids = [_send(ana, f"Mensaje {i}").json()["id"] for i in range(svc.PER_DAY - 1)]
    assert _code(_send(ana)) == (429, "rate_limited")
    assert _code(_answer(admin, ids[0], "  ")) == (400, "message_empty")
    assert [m["id"] for m in _box(admin)["messages"]] == ids  # oldest first
    assert [m["id"] for m in _mine(ana)] == ids[::-1]


def test_pages(register, db, monkeypatch):
    admin, ana = register("Admin", admin=True), register("Ana")
    monkeypatch.setattr(svc, "PAGE", 2)
    ids = [_send(ana, str(i)).json()["id"] for i in range(3)]
    first, rest = _box(admin), _box(admin, offset=2)
    assert first["more"] and not rest["more"]
    assert [m["id"] for m in first["messages"] + rest["messages"]] == ids


def test_two_answers_at_once_only_one_counts(register, db):
    """Two people of the administration answer the same message: the second one is told."""
    one, two, ana = register("Una", admin=True), register("Dúas", admin=True), register("Ana")
    mid = _send(ana).json()["id"]
    if db.get_bind().dialect.name == "sqlite":  # one connection at a time: in turns
        codes = [_answer(one, mid, "a").status_code, _answer(two, mid, "b").status_code]
    else:
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda c: _answer(c, mid, "respuesta").status_code, (one, two)))
    assert sorted(codes) == [200, 409]
    db.rollback()
    assert len(db.scalars(select(Notification).where(Notification.kind == "feedback_reply")).all()) == 1


def test_several_people_writing_at_once_and_the_first_notice_of_the_day(register, db):
    """Each one tells the same administrators at the same moment: nobody gets an error."""
    # 9 and 10 go the other way round as text, which is how the notices are told apart: that is what clashed
    admins = [User(id=i, email=f"{i}@example.com", display_name=str(i), password_hash="x", is_admin=True) for i in (999, 1000, 1001)]
    db.add_all(admins)
    db.commit()
    people = [register(f"Persoa{i}") for i in range(4)]
    at_once = 1 if db.get_bind().dialect.name == "sqlite" else len(people)  # one connection at a time there
    with ThreadPoolExecutor(at_once) as pool:
        for _ in range(svc.PER_DAY):  # the clash needs some luck
            db.execute(delete(Notification))
            db.commit()
            assert [r.status_code for r in pool.map(_send, people)] == [201] * len(people)
            told = db.scalars(select(Notification.user_id).where(Notification.kind == "feedback")).all()
            db.commit()
            assert set(told) == {a.id for a in admins}
            # one now and at most another for what arrived meanwhile, each by push and by e-mail
            assert 2 * len(admins) <= len(told) <= 4 * len(admins)


@pytest.mark.parametrize(("deadlocks", "told"), [(2, 2), (1000, 0)])
def test_a_deadlock_writing_the_notice_never_loses_the_message(register, db, monkeypatch, deadlocks, told):
    """MariaDB undoes one of two that clash: it is tried again, and what was written stays in any case."""
    admin, ana = register("Admin", admin=True), register("Ana")
    left, real = [deadlocks], dispatcher._tell

    def clashing(*args):
        if left[0]:
            left[0] -= 1
            raise OperationalError("INSERT", {}, Exception(1213, "Deadlock found"))
        real(*args)

    monkeypatch.setattr(dispatcher, "_tell", clashing)
    assert _send(ana).status_code == 201
    assert len(_box(admin)["messages"]) == 1
    assert len(db.scalars(select(Notification).where(Notification.kind == "feedback")).all()) == told  # push and e-mail


def test_the_notices_say_nothing_of_what_was_written(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana).json()["id"]
    _send(ana, "Otra")
    _answer(admin, mid, "La respuesta secreta")
    db.rollback()
    notes = {n.kind: n for n in db.scalars(select(Notification).where(Notification.kind.like("feedback%")))}
    assert set(notes) == {"feedback", "feedback_reply"}
    assert notes["feedback"].user_id == _me(admin)["id"] and notes["feedback_reply"].user_id == _me(ana)["id"]
    for loc, title in (("es", "Te han contestado"), ("gl", "Contestáronche")):
        user = db.get(User, notes["feedback_reply"].user_id)
        user.locale = loc
        m = Dispatcher(notifiers={}).build_message(notes["feedback_reply"], user)
        assert m.title == title and m.url.endswith("/feedback") and "secreta" not in m.body and "{" not in m.body
    m = Dispatcher(notifiers={}).build_message(notes["feedback"], db.get(User, notes["feedback"].user_id))
    assert m.url.endswith("/admin?tab=feedback") and "1" in m.body
    db.rollback()


# ------------------------------------------------------------------ the notice to the administration


def _reachable(db):
    """An administrator with a phone and a confirmed address, and what each one gets."""
    db.execute(delete(Notification))  # «confirm your address», from signing up
    db.execute(update(User).values(email_verified_at=utcnow()))
    for u in db.scalars(select(User).where(User.is_admin.is_(True))):
        db.add(PushSubscription(user_id=u.id, endpoint=f"https://push.example/{u.id}", endpoint_hash=f"{u.id}", p256dh="k", auth="a"))
    db.commit()
    return FakeNotifier("push"), FakeNotifier("email")


def _deliver(db, push, email):
    """What the worker does now: how many of the mailbox it has sent to the phone and by e-mail."""
    db.rollback()
    before = len(push.sent), len(email.sent)
    Dispatcher(notifiers={"push": push, "email": email}).process_pending(db)
    return len(push.sent) - before[0], len(email.sent) - before[1]


def _later(db, **delta):
    """Time goes by for the notices."""
    for n in db.scalars(select(Notification)):
        n.next_attempt_at -= timedelta(**delta)
    db.commit()


def test_every_message_is_told_by_both_ways_also_on_the_same_day(register, db):
    register("Admin", admin=True)
    ana = register("Secreta")
    push, email = _reachable(db)
    _send(ana, "Texto privado")
    assert _deliver(db, push, email) == (1, 1)
    _later(db, hours=1)
    assert _deliver(db, push, email) == (0, 0)  # nothing new
    _send(ana, "Otro texto privado")
    assert _deliver(db, push, email) == (1, 1)
    for _, m in push.sent + email.sent:
        letter = f"{m.title} {m.body} {m.subject} {m.mail}"
        assert "privado" not in letter and "Secreta" not in letter
        assert m.url.endswith("/admin?tab=feedback")
    assert "1" in push.sent[0][1].body and "2" in push.sent[1][1].body


def test_what_arrives_together_is_told_together(register, db):
    register("Admin", admin=True)
    ana = register("Ana")
    push, email = _reachable(db)
    _send(ana)
    assert _deliver(db, push, email) == (1, 1)
    for _ in range(3):
        _send(ana)
        assert _deliver(db, push, email) == (0, 0)
    _later(db, minutes=15)
    assert _deliver(db, push, email) == (1, 1)
    assert "4" in push.sent[-1][1].body and "4" in email.sent[-1][1].body


def test_nothing_is_told_of_what_is_already_answered(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    push, email = _reachable(db)
    mid = _send(ana).json()["id"]
    db.execute(update(Notification).values(next_attempt_at=utcnow() + timedelta(minutes=5)))
    db.commit()
    admin.post(f"{API}/admin/feedback/{mid}/archive")
    _later(db, minutes=15)
    assert _deliver(db, push, email) == (0, 0)
    assert set(db.scalars(select(Notification.status).where(Notification.kind == "feedback"))) == {"skipped"}
    _later(db, minutes=15)
    _send(ana)
    assert _deliver(db, push, email) == (1, 1)


def test_a_failed_email_is_sent_again_and_the_phone_is_left_alone(register, db):
    register("Admin", admin=True)
    ana = register("Ana")
    push, email = _reachable(db)
    email.result = Delivery.RETRY
    _send(ana)
    assert _deliver(db, push, email) == (1, 1)
    email.result = Delivery.OK
    _later(db, minutes=1)
    assert _deliver(db, push, email) == (0, 1)
    _later(db, hours=1)
    assert _deliver(db, push, email) == (0, 0)


def test_the_notice_waits_for_the_quiet_hours_to_end(register, db):
    register("Admin", admin=True)
    ana = register("Ana")
    push, email = _reachable(db)
    now = utcnow()
    minute = now.hour * 60 + now.minute
    quiet = {"timezone": "UTC", "quiet_start": (minute - 60) % 1440, "quiet_end": (minute + 60) % 1440}
    db.execute(update(User).where(User.is_admin.is_(True)).values(**quiet))
    db.commit()
    for _ in range(2):
        _send(ana)
        assert _deliver(db, push, email) == (0, 0)
    db.execute(update(User).values(quiet_start=None, quiet_end=None))
    db.commit()
    _later(db, hours=2)
    assert _deliver(db, push, email) == (1, 1)
    assert "2" in push.sent[-1][1].body


def test_after_a_stop_of_the_worker_one_notice_is_enough(register, db):
    register("Admin", admin=True)
    ana = register("Ana")
    push, email = _reachable(db)
    for _ in range(4):
        _send(ana)
        _later(db, hours=1)
    assert _deliver(db, push, email) == (1, 1)
    assert "4" in push.sent[-1][1].body


def test_the_number_in_the_menu_is_for_the_administration(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    first, second = _send(ana).json()["id"], _send(ana).json()["id"]
    assert _me(admin)["admin_waiting"] == 2 and "admin_waiting" not in _me(ana)
    _box(admin)
    assert _me(admin)["admin_waiting"] == 2  # looking is not enough
    _answer(admin, first)
    assert _me(admin)["admin_waiting"] == 1
    admin.post(f"{API}/admin/feedback/{second}/archive")
    assert _me(admin)["admin_waiting"] == 0


def test_the_panel_says_where_the_notices_reach_you(register, db, monkeypatch):
    admin = register("Admin", admin=True)
    where = lambda: admin.get(f"{API}/admin/overview").json()["notices_to_you"]  # noqa: E731
    assert where() == {"push": False, "email": False}
    _reachable(db)
    monkeypatch.setattr(Settings, "push_enabled", property(lambda s: True))
    monkeypatch.setattr(Settings, "email_enabled", property(lambda s: True))
    assert where() == {"push": True, "email": True}


def test_the_notice_of_an_answer_can_be_turned_off(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    prefs = ana.get(f"{API}/me/notifications").json()["preferences"]
    assert {(p["channel"], p["enabled"]) for p in prefs if p["kind"] == "feedback_reply"} == {("push", True), ("email", True)}
    off = [{"channel": c, "kind": "feedback_reply", "enabled": False} for c in ("push", "email")]
    assert ana.put(f"{API}/me/notifications", json={"preferences": off}).status_code == 200
    db.execute(update(User).values(email_verified_at=utcnow()))
    db.commit()
    _answer(admin, _send(ana).json()["id"])
    db.rollback()
    email = FakeNotifier("email", Delivery.OK)
    note = db.scalar(select(Notification).where(Notification.kind == "feedback_reply"))
    Dispatcher(notifiers={"email": email}).process_pending(db, ids=[note.id])
    db.refresh(note)
    assert note.status == "skipped" and not email.sent


def test_personal_data_goes_with_the_account(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    _answer(admin, _send(ana, "Mi idea").json()["id"], "Vale")
    (told,) = ana.get(f"{API}/me/export").json()["feedback"]
    assert told["text"] == "Mi idea" and told["reply"] == "Vale" and "Admin" not in str(told)
    bea = register("Bea")
    kept = _send(bea, "Se queda").json()["id"]
    _answer(admin, kept)
    assert ana.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code in (200, 204)
    db.rollback()
    assert [m.id for m in db.scalars(select(Feedback))] == [kept]
    svc.forget(db, db.scalar(select(User).where(User.display_name == "Admin")))
    db.commit()
    assert _mine(bea)[0]["reply"] == "¡Gracias!"  # the answer stays, unsigned
    db.rollback()
    assert db.get(Feedback, kept).closed_by is None


def test_closed_messages_go_after_a_year(register, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    old, fresh, waiting = (_send(ana, t).json()["id"] for t in ("vieja", "reciente", "sin leer"))
    _answer(admin, old)
    admin.post(f"{API}/admin/feedback/{fresh}/archive")
    db.rollback()
    long_ago = utcnow() - timedelta(days=366)
    db.execute(update(Feedback).where(Feedback.id != fresh).values(created_at=long_ago))
    db.execute(update(Feedback).where(Feedback.id == old).values(closed_at=long_ago))
    db.commit()
    assert retention.purge(db)["feedback_closed"] == 1
    db.commit()
    assert set(db.scalars(select(Feedback.id))) == {fresh, waiting}  # nobody has read the last one yet


def test_the_kinds_match_the_app():
    from ptaspoly_api.routers.feedback import FeedbackIn

    kinds = typing.get_args(FeedbackIn.model_fields["kind"].annotation)
    assert kinds == ("idea", "complaint", "bug", "praise") and all(len(k) <= 10 for k in kinds)
