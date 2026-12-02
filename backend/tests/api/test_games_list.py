"""The games list never drops a running game; finished ones come in pages (#21)."""

from datetime import timedelta

from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game
from ptaspoly_api.routers.games import FINISHED_PAGE

from .conftest import API


def _make_games(client, db, n_finished, n_active=1):
    ids = [client.post(f"{API}/games", json={"name": f"P{i}", "settings": {}}).json()["id"]
           for i in range(n_finished + n_active)]
    now = utcnow()
    for i, gid in enumerate(ids):
        g = db.scalar(select(Game).where(Game.public_id == gid))
        # the running ones are the oldest: they must still be listed
        g.created_at = now - timedelta(days=1000 - i) if i < n_active else now - timedelta(minutes=len(ids) - i)
        if i >= n_active:
            g.status = "finished"
    db.commit()
    return ids[:n_active], ids[n_active:]


def test_old_running_games_are_never_cut_off(register, db, monkeypatch):
    c = register("Ana")
    monkeypatch.setattr("ptaspoly_api.routers.games.check_rate_limit", lambda *a, **k: None)
    live, finished = _make_games(c, db, FINISHED_PAGE + 7, n_active=2)
    rows = c.get(f"{API}/games").json()
    assert {r["id"] for r in rows if r["status"] == "lobby"} == set(live)
    listed_finished = [r["id"] for r in rows if r["status"] == "finished"]
    assert listed_finished == finished[::-1][:FINISHED_PAGE]  # newest first

    page = c.get(f"{API}/games/finished", params={"offset": FINISHED_PAGE}).json()
    assert [r["id"] for r in page["games"]] == finished[::-1][FINISHED_PAGE:] and page["more"] is False
    first = c.get(f"{API}/games/finished", params={"offset": 0, "limit": 5}).json()
    assert len(first["games"]) == 5 and first["more"] is True


def test_finished_pages_are_only_mine(register):
    a, b = register("Ana"), register("Bea")
    a.post(f"{API}/games", json={"name": "De Ana", "settings": {}})
    assert b.get(f"{API}/games/finished").json() == {"games": [], "more": False}
    assert b.get(f"{API}/games/finished", params={"limit": 999}).status_code == 422
