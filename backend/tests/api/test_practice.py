"""The practice game (v3): you and two bots who answer at once, without a clock or notices, and that
counts for nothing."""

from datetime import timedelta

from sqlalchemy import func, select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import (
    Achievement,
    AuctionRow,
    Game,
    GameEvent,
    GameFeats,
    GameParticipant,
    Notification,
    User,
)
from ptaspoly_api.services import achievements, bots, retention
from ptaspoly_api.services.games import run_timeouts, send_reminders

from .conftest import API


def _start(client):
    r = client.post(f"{API}/games/practice")
    assert r.status_code == 201, r.text
    return r.json()


def _act(client, game, type_, **extra):
    r = client.post(f"{API}/games/{game['id']}/actions", json={"type": type_, "version": game["version"], **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _play(client, game):
    """One sensible move of the person; the bots answer inside it."""
    allowed = game["allowed_actions"]
    for a in game["auctions"]:
        if a["my_bid"] is None:
            r = client.post(f"{API}/games/{game['id']}/auctions/{a['key']}/bid", json={"amount": None})
            assert r.status_code == 200, r.text
            return r.json()
    for type_ in ("roll", "decline", "auto_liquidate", "end_turn"):
        if type_ in allowed:
            return _act(client, game, type_)["game"]
    raise AssertionError(allowed)


def test_it_starts_at_once_with_two_bots_and_no_clock(register, db):
    a = register("Ana")
    game = _start(a)
    assert game["practice"] is True and game["status"] == "active" and game["public"] is False
    assert sorted(p["is_bot"] for p in game["participants"]) == [False, True, True]
    assert game["my_turn"] is True and game["turn_deadline"] is None
    assert game["settings"]["jail"] == "grandma" and game["settings"]["rules"]["max_rounds"] == 10
    assert game["tone"] == "all"
    # nobody else gets in, nor sees it
    b = register("Bea")
    assert b.get(f"{API}/games/{game['id']}").status_code == 404
    assert b.get(f"{API}/games/public").json()["games"] == []


def test_the_bots_play_inside_your_move(register, db, dice):
    a = register("Ana")
    game = _start(a)
    r = _act(a, game, "roll")
    while "end_turn" not in r["game"]["allowed_actions"]:
        r = {"game": _play(a, r["game"])}
    r = _act(a, r["game"], "end_turn")
    assert r["game"]["my_turn"] is True
    kinds = [e["kind"] for e in r["events"]]
    assert kinds.count("dice_rolled") >= 2  # both bots, told in the same answer
    seqs = [e["seq"] for e in r["events"]]
    assert seqs == sorted(set(seqs))


def test_a_whole_game_without_the_worker_that_counts_for_nothing(register, db, monkeypatch):
    monkeypatch.setattr("ptaspoly_api.security.check_rate_limit", lambda *a, **k: None)
    monkeypatch.setattr("ptaspoly_api.routers.games.check_rate_limit", lambda *a, **k: None)
    a, b = register("Ana"), register("Bea")
    game = _start(a)
    for _ in range(400):
        if game["status"] == "finished":
            break
        assert game["my_turn"] is True and game["turn_deadline"] is None
        game = _play(a, game)
    assert game["status"] == "finished"
    ana = db.scalar(select(User).where(User.display_name == "Ana"))
    assert db.scalar(select(Notification.kind).where(Notification.user_id == ana.id, Notification.game_id.is_not(None))) is None
    assert db.scalar(select(func.count()).select_from(AuctionRow).where(AuctionRow.status == "open")) == 0
    # numbers, achievements, news, the page friends see, and the list of the past
    assert a.get(f"{API}/me/stats").json()["games"]["played"] == 0
    achievements.read_games(db)
    db.expire_all()
    assert db.scalar(select(GameFeats)) is None
    assert db.scalar(select(func.count()).select_from(Achievement).where(Achievement.user_id == ana.id)) == 0
    home = a.get(f"{API}/me/plaza").json()
    assert home["started"] is False and home["news"] == []
    assert a.get(f"{API}/games").json() == [] and a.get(f"{API}/games/finished").json()["games"] == []
    # but it can still be looked at, without a rematch: there is «another one»
    assert a.get(f"{API}/games/{game['id']}").json()["practice"] is True
    assert a.post(f"{API}/games/{game['id']}/rematch").status_code == 409
    assert b.get(f"{API}/me/plaza").json()["news"] == []


def test_one_each_and_it_can_be_dropped(register, db):
    a, b = register("Ana"), register("Bea")
    first, other = _start(a), _start(b)
    second = _start(a)
    assert a.get(f"{API}/games/{first['id']}").status_code == 404
    assert [g["id"] for g in a.get(f"{API}/games").json()] == [second["id"]]
    assert a.get(f"{API}/games").json()[0]["practice"] is True
    # nobody drops somebody else's, and only a practice game is dropped like this
    assert b.delete(f"{API}/games/{second['id']}/practice").status_code == 404
    real = a.post(f"{API}/games", json={"name": "De verdad", "bots": 1}).json()["id"]
    assert a.post(f"{API}/games/{real}/start").status_code == 200
    assert a.delete(f"{API}/games/{real}/practice").status_code == 409
    assert a.delete(f"{API}/games/{second['id']}/practice").status_code == 204
    db.expire_all()
    assert {g.public_id for g in db.scalars(select(Game))} == {real, other["id"]}


def test_no_clock_even_on_holiday_or_after_autopilot(register, db, dice):
    a = register("Ana")
    game = _start(a)
    until = (utcnow() + timedelta(days=3)).isoformat() + "Z"
    assert a.patch(f"{API}/me", json={"away_until": until}).status_code == 200
    assert a.get(f"{API}/games/{game['id']}").json()["turn_deadline"] is None
    r = a.post(f"{API}/games/{game['id']}/autopilot", json={"on": True}).json()
    assert r["turn_deadline"] is not None  # then the worker plays, as anywhere else
    assert a.post(f"{API}/games/{game['id']}/autopilot", json={"on": False}).json()["turn_deadline"] is None
    far = utcnow() + timedelta(days=30)
    assert run_timeouts(db, dice, now=far) == 0 and send_reminders(db, now=far) == 0


def test_the_worker_goes_on_if_it_was_cut_short(register, db, dice, monkeypatch):
    a = register("Ana")
    game = _start(a)
    with monkeypatch.context() as m:
        m.setattr("ptaspoly_api.services.practice.MAX_BOT_TURNS", 0)
        while game["my_turn"]:
            game = _play(a, game)
    for _ in range(4):
        run_timeouts(db, dice)
        bots.bid_open_auctions(db, dice)
    assert a.get(f"{API}/games/{game['id']}").json()["my_turn"] is True


def test_a_week_untouched_deletes_it_and_so_does_the_account(register, db):
    a, b = register("Ana"), register("Bea")
    old, recent = _start(a)["id"], _start(b)["id"]
    ago = utcnow() - timedelta(days=8)
    gid = db.scalar(select(Game.id).where(Game.public_id == old))
    db.execute(update(Game).values(created_at=ago))
    db.execute(update(GameEvent).where(GameEvent.game_id == gid).values(created_at=ago))
    assert retention.purge(db)["practice"] == 1
    db.commit()
    assert set(db.scalars(select(Game.public_id))) == {recent}
    r = b.request("DELETE", f"{API}/me", json={"password": "una-contraseña-larga"})
    assert r.status_code == 204, r.text
    db.rollback()  # a fresh snapshot: MariaDB reads are repeatable within a transaction
    assert db.scalar(select(Game)) is None and db.scalar(select(GameParticipant)) is None


def test_the_administration_does_not_count_them(register, db):
    admin, a = register("Admin", admin=True), register("Ana")
    _start(a)
    assert admin.get(f"{API}/admin/overview").json()["games"]["active"] == 0
    assert admin.get(f"{API}/admin/games?filter=active").json().get("games") == []


def test_not_too_many_an_hour(register):
    a = register("Ana")
    codes = [a.post(f"{API}/games/practice").status_code for _ in range(11)]
    assert codes[-1] == 429 and codes[0] == 201
