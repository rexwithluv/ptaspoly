"""The mailbox in a private GitHub repository (services/mailbox_issues.py), against a pretend GitHub."""

import json
import re
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select, update

from ptaspoly_api.db import get_sessionmaker, utcnow
from ptaspoly_api.models import Feedback, FeedbackIssueGone, FeedbackSync, Notification, User
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services import feedback as feedback_svc
from ptaspoly_api.services import mailbox_issues as mi
from ptaspoly_api.services import retention
from ptaspoly_api.settings import get_settings

from .conftest import API, PASSWORD

REPO = "ana/buzon"


class FakeGitHub:
    """Enough of the API: the repository, its issues, their labels and comments, and deleteIssue."""

    def __init__(self):
        self.issues, self.comments, self.asked = {}, {}, []
        self.private, self.fail, self.lose_answer, self.can_delete, self.on_create = True, None, False, True, None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path.removeprefix(f"/repos/{REPO}"), request.method
        body = json.loads(request.content) if request.content else {}
        self.asked.append((method, path, body))
        assert request.headers["authorization"] == "Bearer secreta" and request.url.host == "api.github.com"
        if self.fail:
            if isinstance(self.fail, Exception):
                raise self.fail
            return httpx.Response(*self.fail[:1], headers=self.fail[1] if len(self.fail) > 1 else None, json={})
        if path == "/graphql":
            number = int(body["variables"]["id"].removeprefix("node"))
            if not self.can_delete:
                return httpx.Response(200, json={"data": {"deleteIssue": None}, "errors": [{"type": "FORBIDDEN"}]})
            del self.issues[number]
            return httpx.Response(200, json={"data": {}})
        if path == "":
            return httpx.Response(200, json={"private": self.private})
        if path == "/issues" and method == "POST":
            n = 100 + len(self.issues)
            self.issues[n] = {"number": n, "node_id": f"node{n}", "state": "open", "state_reason": None, "milestone": None, "comments": 0,
                              "title": body["title"], "body": body["body"], "labels": [{"name": x} for x in body["labels"]]}
            if self.on_create:
                self.on_create()
            if self.lose_answer:
                self.lose_answer = False
                raise httpx.ReadTimeout("late")
            return httpx.Response(201, json=self.issues[n])
        if path == "/issues":
            page, everything = int(request.url.params["page"]), list(self.issues.values())
            return httpx.Response(200, json=everything[(page - 1) * 100:page * 100])
        n = int(re.match(r"/issues/(\d+)", path)[1])
        if n not in self.issues:
            return httpx.Response(410, json={})
        if path.endswith("/labels"):
            self.issues[n]["labels"] += [{"name": x} for x in body["labels"]]
            return httpx.Response(200, json=[])
        if path.endswith("/comments"):
            return httpx.Response(200, json=self.comments.get(n, [])[(int(request.url.params["page"]) - 1) * 100:][:100])
        return httpx.Response(200, json=self.issues[n])

    def comment(self, n, *texts):
        self.comments.setdefault(n, []).extend({"body": t} for t in texts)
        self.issues[n]["comments"] = len(self.comments[n])

    def close(self, n, reason="completed", milestone=None):
        self.issues[n].update(state="closed", state_reason=reason, milestone={"title": milestone} if milestone else None)

    def created(self):
        return [b for m, p, b in self.asked if (m, p) == ("POST", "/issues")]


@pytest.fixture
def on(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "mailbox_repo", REPO)
    monkeypatch.setattr(s, "mailbox_token", "secreta")
    monkeypatch.setattr(s, "version", "v3.1.0")
    return s


@pytest.fixture
def github():
    return FakeGitHub()


@pytest.fixture
def box(app, on, github):
    return mi.Mailbox(get_sessionmaker(), on, httpx.MockTransport(github))


def _step(box):
    """One step now, without the waits between them."""
    box.not_before = box.next_read = box.next_check = float("-inf")
    with box.sessions() as db:
        long_ago = utcnow() - timedelta(days=1)
        db.execute(update(Feedback).where(Feedback.issue_tried_at.is_not(None)).values(issue_tried_at=long_ago))
        db.execute(update(FeedbackIssueGone).values(next_try_at=long_ago))
        db.commit()
    box.step()


def _send(c, text="Una idea", kind="idea", told=True):
    r = c.post(f"{API}/feedback", json={"kind": kind, "text": text, "told": told})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _mine(c):
    return c.get(f"{API}/feedback").json()["messages"][0]


def _admin(c, status="open"):
    return c.get(f"{API}/admin/feedback", params={"status": status}).json()


def _row(mid):
    with get_sessionmaker()() as db:
        return db.get(Feedback, mid)


def _told():
    with get_sessionmaker()() as db:
        return db.scalars(select(Notification).where(Notification.kind == "feedback_done")).all()


def _problem(admin):
    return admin.get(f"{API}/admin/overview").json()["feedback"]["problem"]


def test_what_goes_says_nothing_about_who_wrote_it_and_nothing_in_it_works(register, box, github):
    ana = register("Anuska")
    me = ana.get(f"{API}/me").json()
    text = "Hola @rexwithluv\n```\n![x](https://malo.example/p.png) #12"
    mid = _send(ana, text, "bug")
    _step(box)
    (sent,) = github.created()
    assert set(sent) == {"title", "body", "labels"} and sent["labels"] == ["buzon", "fallo"]
    assert sent["body"].startswith(f"Mensaje {mid} del buzón\n") and "v3.1.0" in sent["body"]
    assert f"````text\n{text}\n````" in sent["body"]  # longer than the ``` inside: it all stays as plain text
    everything = json.dumps(github.asked, ensure_ascii=False).lower()
    for secret in ("anuska", me["email"].lower(), (me["username"] or "anuska").lower()):
        assert secret not in everything
    assert _row(mid).issue_number == 100
    _step(box)
    assert len(github.created()) == 1


def test_only_what_was_sent_with_the_notice_on_screen(register, box, github, on, monkeypatch):
    ana = register("Ana")
    assert ana.get(f"{API}/feedback").json()["shared"] is True
    _send(ana, "De una app sin el aviso", told=False)
    monkeypatch.setattr(on, "mailbox_repo", "")
    assert ana.get(f"{API}/feedback").json()["shared"] is False
    _send(ana, "Antes de conectar nada")
    quiet = mi.Mailbox(get_sessionmaker(), on, httpx.MockTransport(github))
    quiet.step()
    assert not github.asked  # without a repository, not a single request
    monkeypatch.setattr(on, "mailbox_repo", REPO)
    _step(box)
    assert not github.created()


def test_nothing_is_answered_or_closed_by_itself(register, box, github):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana)
    assert _mine(ana)["progress"] == "received"
    _step(box)
    github.comment(100, "Resumen: es buena idea", "**Borrador:** Vieja", "Borrador: ¡Buena idea!\n\nLa apuntamos.", "Otra nota")
    _step(box)
    (m,) = _admin(admin)["messages"]
    assert m["draft"] == "¡Buena idea!\n\nLa apuntamos." and m["issue"] == {"number": 100, "url": f"https://github.com/{REPO}/issues/100"}
    assert m["status"] == "open" and m["reply"] is None
    mine = _mine(ana)
    assert mine["reply"] is None and mine["progress"] == "received" and not mine["unread"]
    assert "apuntamos" not in str(ana.get(f"{API}/feedback").json()) + str(ana.get(f"{API}/me/export").json())
    assert not {"draft", "issue", "issue_number"} & set(mine)
    github.issues[100]["labels"].append({"name": "En-Ello"})
    _step(box)
    assert _mine(ana)["progress"] == "doing" and _row(mid).status == "open" and not _told()


def test_answered_here_a_label_there_without_the_answer(register, box, github):
    admin, ana = register("Admin", admin=True), register("Ana")
    first, second = _send(ana, "Una"), _send(ana, "Otra")
    _step(box)
    admin.post(f"{API}/admin/feedback/{first}/reply", json={"text": "Respuesta privada"})
    admin.post(f"{API}/admin/feedback/{second}/archive")
    _step(box)
    _step(box)
    labels = [b["labels"] for m, p, b in github.asked if p.endswith("/labels")]
    assert labels == [["contestado"], ["archivado"]] and "privada" not in str(github.asked)
    assert _row(second).status == "archived"  # its issue is still open: that does not open it again


def test_done_when_its_version_is_running_and_told_once(register, box, github, on, monkeypatch):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana)
    _step(box)
    github.close(100, milestone="v3.2.0")
    _step(box)
    m = _mine(ana)
    assert m["progress"] == "doing" and m["done_in"] is None and not _told()
    assert _row(mid).status == "archived" and _admin(admin)["counts"] == {"open": 0, "answered": 0, "archived": 1}
    for version in ("v3.1.9", "dev", "v3.2.0"):
        assert not _told()
        monkeypatch.setattr(on, "version", version)
        _step(box)
    m = _mine(ana)
    assert (m["progress"], m["done_in"], m["unread"]) == ("done", "v3.2.0", True)
    assert ana.get(f"{API}/me").json()["feedback_replies"] == 1
    ana.post(f"{API}/feedback/read")
    assert not _mine(ana)["unread"] and ana.get(f"{API}/me").json()["feedback_replies"] == 0
    _step(box)
    (note,) = _told()
    with get_sessionmaker()() as db:
        user = db.get(User, note.user_id)
        for loc, title in (("es", "Ya está hecho"), ("gl", "Xa está feito")):
            user.locale = loc
            msg = Dispatcher(notifiers={}).build_message(note, user)
            assert msg.title == title and "3.2.0" in msg.body and "{" not in msg.body and msg.url.endswith("/feedback")
        note.payload = {"version": ""}
        assert "{" not in Dispatcher(notifiers={}).build_message(note, user).body
        db.rollback()
    assert not _mine(ana)["unread"]
    admin.post(f"{API}/admin/feedback/{mid}/reply", json={"text": "¡Gracias!"})  # it can still be answered
    assert _mine(ana)["unread"]


def test_closed_without_a_version_not_planned_and_opened_again(register, box, github):
    ana = register("Ana")
    mid = _send(ana)
    _step(box)
    github.close(100, "not_planned")
    _step(box)
    assert _mine(ana)["progress"] == "read" and _row(mid).status == "archived" and not _told()
    github.issues[100].update(state="open", state_reason="reopened")
    _step(box)
    assert _mine(ana)["progress"] == "received" and _row(mid).status == "open"
    github.close(100, milestone="Ideas")  # not a version
    _step(box)
    assert _mine(ana)["progress"] == "done" and _mine(ana)["done_in"] is None and len(_told()) == 1


def test_an_answer_that_never_came_back_does_not_repeat_the_issue(register, box, github):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana)
    github.lose_answer = True
    _step(box)
    assert _row(mid).issue_number is None and _problem(admin) == "down"
    _step(box)
    assert _row(mid).issue_number == 100 and len(github.created()) == 1 and _problem(admin) is None


def test_two_workers_send_it_once(register, box, github, on):
    ana = register("Ana")
    _send(ana)
    other = mi.Mailbox(get_sessionmaker(), on, httpx.MockTransport(github))
    github.on_create = lambda: (setattr(github, "on_create", None), other.step())
    box.step()
    assert len(github.created()) == 1


@pytest.mark.parametrize(("fail", "problem", "wait"), [
    ((401,), "key", 300), ((403,), "key", 300), ((404,), "repo", 300), ((301,), "repo", 300), ((500,), "down", 60),
    ((403, {"x-ratelimit-remaining": "0"}), "down", 900), ((429, {"retry-after": "120"}), "down", 120),
    (httpx.ConnectError("no"), "down", 60),
])
def test_problems_are_said_and_nothing_is_lost(register, box, github, fail, problem, wait, monkeypatch):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana)
    github.fail = fail
    monkeypatch.setattr(mi.time, "monotonic", lambda: 1000.0)
    box.step()  # does not raise
    assert _problem(admin) == problem and box.not_before == 1000 + wait
    before = len(github.asked)
    box.step()
    assert len(github.asked) == before  # it waits
    github.fail = None
    _step(box)
    assert _row(mid).issue_number == 100 and _problem(admin) is None


def test_no_key_and_a_repository_that_is_not_private(register, box, github, on, monkeypatch):
    admin, ana = register("Admin", admin=True), register("Ana")
    _send(ana)
    github.private = False
    _step(box)
    assert _problem(admin) == "public" and not github.created()
    github.private = True
    monkeypatch.setattr(on, "mailbox_token", "")
    asked = len(github.asked)
    _step(box)
    assert _problem(admin) == "no_key" and len(github.asked) == asked


def test_deleting_a_message_deletes_its_issue(register, box, github, db):
    admin, ana, bea = register("Admin", admin=True), register("Ana"), register("Bea")
    mine, by_account, old, stays = _send(ana, "Uno"), _send(bea, "Dos"), _send(ana, "Tres"), _send(ana, "Cuatro")
    _step(box)
    assert len(github.issues) == 4
    ana.delete(f"{API}/feedback/{mine}")
    assert bea.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code in (200, 204)
    admin.post(f"{API}/admin/feedback/{old}/archive")
    db.execute(update(Feedback).where(Feedback.id == old).values(closed_at=utcnow() - timedelta(days=400)))
    db.commit()
    assert retention.purge(db)["feedback_closed"] == 1
    db.commit()
    assert {g.feedback_id for g in db.scalars(select(FeedbackIssueGone))} == {mine, by_account, old}
    db.rollback()
    github.can_delete = False
    _step(box)
    assert len(github.issues) == 4 and _problem(admin) == "delete"
    github.can_delete = True
    _step(box)
    assert [mi.mark_of(i) for i in github.issues.values()] == [stays] and _problem(admin) is None
    assert not db.scalars(select(FeedbackIssueGone)).all()


def test_accounts_that_never_confirmed_take_their_issues_too(register, box, github, db):
    ana = register("Ana")
    _send(ana)
    _step(box)
    uid = ana.get(f"{API}/me").json()["id"]
    retention.delete_users(db, [uid])
    db.commit()
    _step(box)
    assert not github.issues


def test_deleted_while_its_issue_was_on_its_way(register, box, github, db):
    ana = register("Ana")
    mid = _send(ana)
    github.on_create = lambda: ana.delete(f"{API}/feedback/{mid}")
    _step(box)
    _step(box)
    assert not github.issues and not db.scalars(select(FeedbackIssueGone)).all()


def test_never_sent_nothing_to_delete(register, box, github, db):
    ana = register("Ana")
    ana.delete(f"{API}/feedback/{_send(ana)}")
    assert not db.scalars(select(FeedbackIssueGone)).all()


def test_an_issue_that_is_not_ours_is_never_deleted(register, box, github, db):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana)
    _step(box)
    github.issues[100]["body"] = "Otra cosa"
    ana.delete(f"{API}/feedback/{mid}")
    _step(box)
    assert 100 in github.issues and _problem(admin) == "delete"


def test_an_issue_deleted_by_hand_does_not_come_back(register, box, github):
    admin, ana = register("Admin", admin=True), register("Ana")
    mid = _send(ana)
    _step(box)
    github.issues.clear()
    admin.post(f"{API}/admin/feedback/{mid}/archive")
    _step(box)
    _step(box)
    assert not github.issues and _row(mid).issue_number is None and _row(mid).status == "archived"


def test_more_than_a_page_and_issues_of_other_things(register, box, github):
    ana = register("Ana")
    mid = _send(ana)
    _step(box)
    ours = github.issues.pop(100)
    github.issues = {n: {**ours, "number": n, "body": "Una nota mía", "state": "closed"} for n in range(1, 131)} | {200: ours | {"number": 200}}
    with get_sessionmaker()() as db:
        db.execute(update(Feedback).values(issue_number=200))
        db.commit()
    github.comment(200, *["nota"] * 100, "Borrador: Hola")
    _step(box)
    assert _row(mid).draft == "Hola" and _row(mid).status == "open"


def test_reads_only_what_changed_since(register, box, github, db):
    _send(register("Ana"))
    _step(box)
    read = db.get(FeedbackSync, 1).read_until
    assert read and abs((utcnow() - read).total_seconds()) < 60


def test_a_strange_failure_does_not_reach_the_turns(register, box, monkeypatch):
    monkeypatch.setattr(box, "send_new", lambda: 1 / 0)
    box.step()
    assert box.not_before > 0


def test_the_worker_does_not_wait_for_it(app, monkeypatch):
    import threading

    from ptaspoly_api.worker import Worker
    w, go = Worker(), threading.Event()
    monkeypatch.setattr(w.mailbox, "step", lambda: go.wait(10))
    w.tick()
    first = w.mailbox_thread
    w.tick()
    assert first.is_alive() and w.mailbox_thread is first
    go.set()
    first.join(5)


def test_drafts_are_found_however_they_are_written():
    for text in ("Borrador: Hola", "**Borrador:** Hola", "borrador:Hola", "**Borrador**: Hola", "### Borrador:\n\nHola"):
        assert mi.draft_in([{"body": text}]) == "Hola", text
    assert mi.draft_in([{"body": "Un borrador: no"}, {"body": None}]) is None
    assert len(mi.draft_in([{"body": "Borrador: " + "a" * 2000}])) == feedback_svc.MAX_TEXT


def test_the_privacy_policy_says_it_only_when_it_happens(client, on, monkeypatch):
    for loc in ("es", "gl"):
        said = client.get(f"{API}/legal/privacy", params={"locale": loc}).json()["markdown"]
        monkeypatch.setattr(on, "mailbox_repo", "")
        plain = client.get(f"{API}/legal/privacy", params={"locale": loc}).json()["markdown"]
        monkeypatch.setattr(on, "mailbox_repo", REPO)
        assert "GitHub" in said and "Anthropic" in said and "GitHub" not in plain and "Anthropic" not in plain
        assert "{" not in said + plain
