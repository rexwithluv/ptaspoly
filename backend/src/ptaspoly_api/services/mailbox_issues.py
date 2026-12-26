"""The mailbox in a private GitHub repository: one unsigned issue per message, and back from it how it goes.

Only the worker talks to GitHub, always outwards. What goes: the kind, the text, the version and a
number; never who wrote it. What comes back: the state of the issue («en-ello», closed, its milestone)
and the last comment that starts with «Borrador:», a draft only the administration sees.

Nothing here answers a message, and nothing closes one unless its issue was closed by hand. A
repository that is not private gets nothing. See docs/DEPLOY.md, section 8.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, sessionmaker

from ..db import utcnow
from ..models import Feedback, FeedbackIssueGone, FeedbackSync
from ..notifications.dispatcher import enqueue
from ..settings import Settings, get_settings
from .changelog import parse_version

log = logging.getLogger("ptaspoly.mailbox")

READ_EVERY_SECONDS = 5 * 60
BATCH = 5  # of each thing in one step
DOING = "en-ello"  # the label that says it is being worked on
KINDS = {"idea": "idea", "complaint": "queja", "bug": "fallo", "praise": "elogio"}
STATUS_LABELS = {"answered": "contestado", "archived": "archivado"}
MARK = re.compile(r"^Mensaje (\d+) del buzón\b")  # the first line of every issue
DRAFT = re.compile(r"^[\s*_>#]*borrador[*_\s]*:[*_]*\s*", re.IGNORECASE)
# what the administration is told: no key, a key that is wrong or expired, a repository that is not there (or the key
# does not reach), one that is not private, GitHub not answering, and a key that cannot delete
PROBLEMS = ("no_key", "key", "repo", "public", "down", "delete")


class GitHubError(Exception):
    def __init__(self, problem: str, detail: str, wait: float = 60):
        super().__init__(f"{problem}: {detail}")
        self.problem, self.wait = problem, wait


class Missing(Exception):
    """That issue is no longer there."""


@dataclass(frozen=True)
class Outgoing:
    id: int
    kind: str
    text: str
    version: str | None
    at: datetime
    tries: int


def write_issue(m: Outgoing) -> dict[str, Any]:
    """The text goes in a code block longer than any run of ` in it: no mention, link or picture works there."""
    fence = "`" * max(3, 1 + max((len(run) for run in re.findall(r"`+", m.text)), default=0))
    short = " ".join(m.text.split())
    return {
        "title": f"{KINDS[m.kind].capitalize()}: {short[:70]}{'…' if len(short) > 70 else ''}",
        "body": f"Mensaje {m.id} del buzón\n\n- Tipo: {KINDS[m.kind]}\n- Versión: {m.version or 'desconocida'}\n"
                f"- Fecha: {m.at.date().isoformat()}\n\n{fence}text\n{m.text}\n{fence}\n",
        "labels": ["buzon", KINDS[m.kind]],
    }


def mark_of(issue: dict[str, Any]) -> int | None:
    m = MARK.match(issue.get("body") or "")
    return int(m[1]) if m and "pull_request" not in issue else None


def draft_in(comments: list[dict[str, Any]]) -> str | None:
    for c in reversed(comments):
        body = c.get("body") or ""
        if m := DRAFT.match(body):
            return body[m.end():].strip()[:1000] or None
    return None


def problem(db: Session) -> str | None:
    """What is wrong with the connection, for the panel. None: nothing, or there is none."""
    s = get_settings()
    if not s.mailbox_repo:
        return None
    row = db.get(FeedbackSync, 1)
    return row.problem if row else None


class GitHub:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.repo = f"/repos/{settings.mailbox_repo}"
        self.http = httpx.Client(base_url="https://api.github.com", timeout=10, transport=transport, headers={
            "Authorization": f"Bearer {settings.mailbox_token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "ptaspoly-mailbox"})

    def call(self, method: str, path: str, **kwargs) -> Any:
        try:
            r = self.http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise GitHubError("down", type(exc).__name__) from exc
        where = f"{method} {path.removeprefix(self.repo) or '/'} -> {r.status_code}"
        if r.status_code == 429 or (r.status_code == 403 and (
                r.headers.get("x-ratelimit-remaining") == "0" or "retry-after" in r.headers)):
            after = r.headers.get("retry-after", "")
            raise GitHubError("down", where, wait=min(int(after), 3600) if after.isdigit() else 900)
        if r.status_code in (401, 403):
            raise GitHubError("key", where, wait=READ_EVERY_SECONDS)
        if r.status_code in (404, 410) and re.search(r"/issues/\d+", path):
            raise Missing(where)
        if r.is_redirect or r.status_code in (404, 410):  # renamed, deleted, or out of the reach of this key
            raise GitHubError("repo", where, wait=READ_EVERY_SECONDS)
        if not r.is_success:
            raise GitHubError("down", where)
        return r.json()

    def check(self) -> None:
        if self.call("GET", self.repo).get("private") is not True:
            raise GitHubError("public", "the repository is not private", wait=READ_EVERY_SECONDS)

    def issues(self, since: datetime | None) -> Iterator[dict[str, Any]]:
        params: dict[str, Any] = {"state": "all", "sort": "updated", "direction": "asc", "per_page": 100, "page": 1}
        if since:
            params["since"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        while True:
            page = self.call("GET", f"{self.repo}/issues", params=params)
            yield from page
            if len(page) < 100:
                return
            params["page"] += 1

    def find(self, feedback_id: int, written_at: datetime) -> int | None:
        """The issue of that message, if there is one: a request may have got there though its answer did not."""
        return next((i["number"] for i in self.issues(written_at - timedelta(minutes=10)) if mark_of(i) == feedback_id), None)

    def last_comments(self, issue: dict[str, Any]) -> list[dict[str, Any]]:
        n = issue.get("comments") or 0
        if not n:
            return []
        page = (n + 99) // 100
        return self.call("GET", f"{self.repo}/issues/{issue['number']}/comments", params={"per_page": 100, "page": page})

    def delete(self, node_id: str) -> None:
        """Deleting an issue is only in the GraphQL API, which answers 200 with the errors inside."""
        r = self.call("POST", "/graphql", json={
            "query": "mutation($id: ID!) { deleteIssue(input: {issueId: $id}) { clientMutationId } }", "variables": {"id": node_id}})
        if r.get("errors"):
            raise GitHubError("delete", str(r["errors"][0].get("type") or "not allowed"))


class Mailbox:
    """What the worker runs again and again. ``step`` never raises; a problem makes it wait before trying again."""

    def __init__(self, sessions: sessionmaker, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.sessions, self.settings = sessions, settings
        self.github = GitHub(settings, transport) if settings.mailbox_repo else None
        self.not_before = self.next_read = self.next_check = float("-inf")

    def step(self) -> None:
        if self.github is None:
            return
        try:
            self.tell_done()  # does not need GitHub: the version may be running now
            if time.monotonic() < self.not_before:
                return
            if not self.settings.mailbox_token:
                raise GitHubError("no_key", "PTASPOLY_MAILBOX_TOKEN is empty", wait=READ_EVERY_SECONDS)
            if time.monotonic() >= self.next_check:
                self.github.check()
                self.next_check = time.monotonic() + READ_EVERY_SECONDS
            self.send_new()
            self.label()
            self.delete_gone()
            if time.monotonic() >= self.next_read:
                self.read_back()
                self.next_read = time.monotonic() + READ_EVERY_SECONDS
                self.tell_done()
                self.note(None)
        except GitHubError as exc:
            log.warning("the mailbox cannot use GitHub: %s", exc)
            self.not_before = time.monotonic() + exc.wait
            self.next_check = float("-inf")
            self.note(exc.problem)
        except Exception:
            log.exception("the mailbox step failed")
            self.not_before = time.monotonic() + 60

    def note(self, problem: str | None, read_until: datetime | None = None) -> None:
        with self.sessions() as db:
            row = db.get(FeedbackSync, 1)
            if row is None:
                db.add(row := FeedbackSync(id=1))
            if read_until:
                row.read_until = read_until
            elif problem or row.problem != "delete":  # that one goes when something is deleted
                row.problem = problem
            db.commit()

    # -------------------------------------------------------------- to GitHub

    def send_new(self) -> None:
        now, going = utcnow(), []
        with self.sessions() as db:
            rows = db.scalars(select(Feedback).where(
                Feedback.shared.is_(True), Feedback.issue_number.is_(None), Feedback.status != "archived",
            ).order_by(Feedback.issue_tried_at, Feedback.id).limit(50).with_for_update(skip_locked=True)).all()
            for m in rows:
                if len(going) == BATCH:
                    break
                if m.issue_tried_at and m.issue_tried_at > now - _wait(m.issue_tries):
                    continue
                m.issue_tried_at, m.issue_tries = now, m.issue_tries + 1  # before asking: it may get there and not come back
                going.append(Outgoing(m.id, m.kind, m.text, m.app_version, m.created_at, m.issue_tries))
            db.commit()
        for m in going:
            number = self.github.find(m.id, m.at) if m.tries > 1 else None
            if number is None:
                number = self.github.call("POST", f"{self.github.repo}/issues", json=write_issue(m))["number"]
            with self.sessions() as db:
                if not db.execute(update(Feedback).where(Feedback.id == m.id).values(issue_number=number)).rowcount:
                    # deleted while it was on its way
                    db.execute(update(FeedbackIssueGone).where(FeedbackIssueGone.feedback_id == m.id).values(
                        issue_number=number, next_try_at=now))
                db.commit()

    def label(self) -> None:
        """Answered or archived here: a label says so there. The answer itself does not go."""
        with self.sessions() as db:
            rows = db.execute(select(Feedback.id, Feedback.issue_number, Feedback.status).where(
                Feedback.issue_number.is_not(None), Feedback.status != Feedback.issue_status,
                Feedback.status.in_(STATUS_LABELS)).limit(BATCH)).all()
        for mid, number, status in rows:
            values: dict[str, Any] = {"issue_status": status}
            try:
                self.github.call("POST", f"{self.github.repo}/issues/{number}/labels", json={"labels": [STATUS_LABELS[status]]})
            except Missing:  # someone deleted the issue by hand: the message stays here, and does not go again
                values = {"issue_status": status, "issue_number": None, "shared": False, "issue_tried_at": None}
            with self.sessions() as db:
                db.execute(update(Feedback).where(Feedback.id == mid).values(**values))
                db.commit()

    def delete_gone(self) -> None:
        """Deleting a message here deletes its issue."""
        now = utcnow()
        with self.sessions() as db:
            rows = db.scalars(select(FeedbackIssueGone).where(FeedbackIssueGone.next_try_at <= now)
                              .order_by(FeedbackIssueGone.id).limit(BATCH).with_for_update(skip_locked=True)).all()
            todo = []
            for g in rows:
                g.tries += 1
                g.next_try_at = now + _wait(g.tries)
                todo.append((g.id, g.feedback_id, g.issue_number, g.written_at, g.tries))
            db.commit()
        for gid, feedback_id, number, written_at, tries in todo:
            if number is None:
                number = self.github.find(feedback_id, written_at)
                if number is None and tries < 4:
                    continue  # it may still be on its way
            try:
                if number is not None:
                    issue = self.github.call("GET", f"{self.github.repo}/issues/{number}")
                    if mark_of(issue) != feedback_id:  # another repository, or its first line was changed: by hand
                        raise GitHubError("delete", f"issue {number} is not the one of that message")
                    self.github.delete(issue["node_id"])
            except Missing:
                pass
            with self.sessions() as db:
                db.execute(delete(FeedbackIssueGone).where(FeedbackIssueGone.id == gid))
                db.execute(update(FeedbackSync).where(FeedbackSync.problem == "delete").values(problem=None))
                db.commit()

    # ------------------------------------------------------------ from GitHub

    def read_back(self) -> None:
        with self.sessions() as db:
            row = db.get(FeedbackSync, 1)
            since = row.read_until - timedelta(minutes=10) if row and row.read_until else None
        began = utcnow()
        for issue in self.github.issues(since):
            mid = mark_of(issue)
            if mid is None:
                continue
            try:
                draft = draft_in(self.github.last_comments(issue))
            except Missing:
                continue
            with self.sessions() as db:
                m = db.scalar(select(Feedback).where(
                    Feedback.id == mid, Feedback.shared.is_(True),
                    or_(Feedback.issue_number == issue["number"], Feedback.issue_number.is_(None)),
                ).with_for_update())
                if m is not None:
                    m.issue_number, m.draft = issue["number"], draft
                    follow(m, issue)
                db.commit()
        self.note(None, read_until=began)

    def tell_done(self) -> None:
        """What was closed for a version is done when that version is running: whoever wrote it is told, once."""
        with self.sessions() as db:
            running = parse_version(self.settings.version)
            rows = db.scalars(select(Feedback).where(
                or_(Feedback.done_in.is_not(None), Feedback.progress == "done"),
                or_(Feedback.progress != "done", Feedback.done_told_at.is_(None)),
            ).with_for_update(skip_locked=True)).all()
            for m in rows:
                if m.done_in and not (running and running >= parse_version(m.done_in)):
                    continue
                m.progress = "done"
                if m.done_told_at is None:
                    m.done_told_at, m.read_at = utcnow(), None
                    enqueue(db, m.user_id, "feedback_done", {"version": (m.done_in or "").removeprefix("v")}, f"feedback_done:{m.id}")
            db.commit()


def follow(m: Feedback, issue: dict[str, Any]) -> None:
    """The state of the issue, as its writer sees it. Closing it is the only thing that closes the message."""
    was_done, closed = m.progress == "done", issue["state"] == "closed"
    m.done_in = None
    if closed and issue.get("state_reason") in (None, "completed"):
        number = parse_version((issue.get("milestone") or {}).get("title"))
        m.done_in = "v{}.{}.{}".format(*number) if number else None
        m.progress = "done" if was_done or number is None else "doing"  # tell_done says when that version runs
    elif closed:
        m.progress = "read"
    else:
        m.progress = "doing" if DOING in {str(label["name"]).lower() for label in issue.get("labels", [])} else "received"
    if closed and m.status == "open":
        m.status = m.issue_status = "archived"
        m.closed_at = utcnow()
    elif not closed and m.status == "archived" and m.closed_by is None:  # opened again
        m.status, m.issue_status, m.closed_at = "open", "open", None


def _wait(tries: int) -> timedelta:
    return timedelta(minutes=min(2 ** (tries - 1), 360))
