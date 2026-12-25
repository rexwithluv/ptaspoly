"""The numbers of one game (v3): for its players, while it is played and when it is over."""

from datetime import timedelta

from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game
from ptaspoly_api.services import bots
from ptaspoly_api.services.game_stats import game_stats
from ptaspoly_api.services.games import final_standings, run_timeouts
from ptaspoly_engine import SeededDice

from .conftest import API
from .test_games import act, setup_game


def _stats(client, gid):
    r = client.get(f"{API}/games/{gid}/stats")
    assert r.status_code == 200, r.text
    return r.json()


def test_only_for_who_plays_and_the_administration(register):
    gid, (a, _b, _c), _ = setup_game(register)
    admin, other = register("Admin", admin=True), register("Dora")
    assert _stats(a, gid)["finished"] is False
    assert other.get(f"{API}/games/{gid}/stats").status_code == 404
    assert admin.get(f"{API}/games/{gid}/stats").status_code == 404  # an admin who does not play looks from the panel
    assert admin.get(f"{API}/admin/games/{gid}/stats").status_code == 200
    assert other.get(f"{API}/admin/games/{gid}/stats").status_code == 403


def test_while_it_is_played_the_worth_is_not_told(register, dice):
    gid, (a, _b, _c), g = setup_game(register)
    dice.queue = [(2, 4)]
    g = act(a, gid, "roll", g["version"]).json()["game"]
    act(a, gid, "buy", g["version"])
    s = _stats(a, gid)
    mine = next(p for p in s["players"] if p["participant_id"] == g["me"])
    assert (mine["turns"], mine["bought"], mine["rolls"]) == (1, 1, 1) and s["sums"][6 - 2] == 1
    assert s["worth"] == [] and s["earned"] is None and s["visited"]["n"] == 1


def test_a_whole_game_adds_up(register, db):
    a = register("Ana")
    gid = a.post(f"{API}/games", json={"name": "X", "settings": {"rules": {"max_rounds": 12}}}).json()["id"]
    for _ in range(3):
        a.post(f"{API}/games/{gid}/bots")
    a.post(f"{API}/games/{gid}/start")
    a.post(f"{API}/games/{gid}/autopilot", json={"on": True})

    dice, game = SeededDice(7), None
    for _ in range(600):
        run_timeouts(db, dice, now=utcnow() + timedelta(seconds=90))
        bots.bid_open_auctions(db, dice, now=utcnow() + timedelta(minutes=5))
        db.expire_all()
        game = db.scalar(select(Game).where(Game.public_id == gid))
        if game.status == "finished":
            break
    assert game.status == "finished"
    s, end = game_stats(db, game), final_standings(db, game)
    # what the events add up to is what the engine says everybody had
    assert s["worth"][-1]["worth"] == {r["participant_id"]: r["worth"] for r in end["rows"] if not r["out"]}
    assert set(s["worth"][0]["worth"].values()) == {1500} and [w["round"] for w in s["worth"]] == list(range(end["round"] + 1))
    assert sum(p["rent"] for p in s["players"]) >= sum(p["rent_paid"] for p in s["players"]) > 0
    assert sum(s["sums"]) == sum(p["rolls"] for p in s["players"])
