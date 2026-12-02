"""Live updates (SSE) and "watching" presence."""

import json
import threading

from sqlalchemy import select

from ptaspoly_api.models import GameParticipant, Notification, User
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.routers import stream

from .conftest import API, FakeNotifier
from .test_games import act, setup_game


def events(body: str):
    out = []
    for block in body.split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line and not line.startswith(":"))
        if lines.get("event"):
            out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_stream_requires_login(client):
    assert client.get(f"{API}/me/stream").status_code == 401


def test_stream_reports_lobby_changes(register, monkeypatch):
    monkeypatch.setattr(stream, "TICK_SECONDS", 0.05)
    monkeypatch.setattr(stream, "MAX_SECONDS", 1.0)
    a, b = register("Ana"), register("Bea")
    gid = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    # Bea joins while Ana's stream is open
    timer = threading.Timer(0.3, lambda: b.post(f"{API}/games/{gid}/join", json={}))
    timer.start()
    r = a.get(f"{API}/me/stream")
    timer.join()
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["x-accel-buffering"] == "no"
    evs = events(r.text)
    assert evs[0][1]["full"] and gid in evs[0][1]["games"]
    first = evs[0][1]["games"][gid]
    assert any(not e["full"] and e["games"].get(gid, first) > first for _, e in evs[1:]), evs


def test_watching_suppresses_push(register, db, monkeypatch):
    monkeypatch.setattr(stream, "TICK_SECONDS", 0.05)
    monkeypatch.setattr(stream, "MAX_SECONDS", 0.3)
    gid, (a, b, c), game = setup_game(register)
    g = act(a, gid, "roll", game["version"]).json()["game"]
    while "end_turn" not in g["allowed_actions"]:
        g = act(a, gid, "decline" if "decline" in g["allowed_actions"] else "roll", g["version"]).json()["game"]
    # Bea has the game open; record presence from inside the stream, then keep it "open"
    monkeypatch.setattr(stream, "_stop_watching", lambda *args: None)
    b.get(f"{API}/me/stream", params={"game": gid})
    act(a, gid, "end_turn", g["version"])  # -> Bea's turn: your_turn notification
    db.rollback()
    bea = db.scalar(select(User).where(User.display_name == "Bea"))
    assert db.scalar(select(GameParticipant.watching_until).where(GameParticipant.user_id == bea.id))
    push = FakeNotifier("push")
    dispatcher = Dispatcher(notifiers={"push": push})
    note = db.scalar(select(Notification).where(Notification.user_id == bea.id, Notification.kind == "your_turn"))
    dispatcher.deliver(db, note)
    assert note.status == "skipped" and note.last_error == "watching"
    assert push.sent == []


def test_presence_cleared_when_stream_closes(register, db, monkeypatch):
    monkeypatch.setattr(stream, "TICK_SECONDS", 0.05)
    monkeypatch.setattr(stream, "MAX_SECONDS", 0.2)
    gid, (a, b, c), _ = setup_game(register)
    b.get(f"{API}/me/stream", params={"game": gid})
    db.rollback()
    assert all(w is None for w in db.scalars(select(GameParticipant.watching_until)))
