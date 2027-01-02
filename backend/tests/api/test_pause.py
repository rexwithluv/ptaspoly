"""A game on hold: nothing moves until a player comes back, and the pause costs nobody any time."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import (
    AuctionRow,
    Game,
    GameEvent,
    GameParticipant,
    LobbyRemoval,
    Notification,
    TradeOfferRow,
    User,
)
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services import bots, comeback, prayers
from ptaspoly_api.services.auctions import resolve_answered, resolve_due
from ptaspoly_api.services.games import resign_everywhere, run_timeouts, send_reminders
from ptaspoly_api.services.trades import expire_offers

from .conftest import API
from .test_games import act, setup_game


@pytest.fixture
def table(register, db):
    """Ana, Bea and Cris, all on autopilot; it is Ana's turn."""
    admin = register("Admin", admin=True)
    gid, people, _ = setup_game(register)
    for p in people:
        assert p.post(f"{API}/games/{gid}/autopilot", json={"on": True}).status_code == 200
    return admin, gid, people


def _game(db, gid) -> Game:
    db.commit()  # what the API has changed since is only seen from a new transaction (MariaDB)
    db.expire_all()
    return db.scalar(select(Game).where(Game.public_id == gid))


def _kinds(db, gid):
    return list(db.scalars(select(GameEvent.kind).where(GameEvent.game_id == _game(db, gid).id).order_by(GameEvent.seq)))


def _worker(db, dice, now):
    return [f(db, dice, now) for f in (run_timeouts, bots.bid_open_auctions, resolve_due, resolve_answered, prayers.resolve_due)] + [
        send_reminders(db, now), expire_offers(db, now)]


def test_on_hold_the_worker_leaves_it_alone(table, db, dice):
    admin, gid, (a, b, _c) = table
    row = admin.get(f"{API}/admin/games").json()["games"][0]
    assert row["all_autopilot"] and row["paused_at"] is None
    shown = admin.post(f"{API}/admin/games/{gid}/pause").json()
    assert shown["paused_at"] and shown["turn_deadline"] is None
    g, now = _game(db, gid), utcnow()
    seats = g.participants
    g.reminder_at = g.prayer_until = now
    db.add(AuctionRow(game_id=g.id, auction_key="a1", square="x", ends_at=now, created_at=now))
    db.add(TradeOfferRow(public_id="t1", game_id=g.id, from_participant_id=seats[0].id, to_participant_id=seats[1].id,
                         payload={}, expires_at=now))
    db.commit()
    before = len(_kinds(db, gid))
    assert _worker(db, dice, now + timedelta(days=30)) == [0] * 7
    assert len(_kinds(db, gid)) == before
    # not stuck either, however long it lasts, and the pause twice is once
    g = _game(db, gid)
    g.paused_at, g.turn_deadline = now - timedelta(days=9), now - timedelta(days=9)
    db.commit()
    assert admin.get(f"{API}/admin/games").json()["counts"]["stuck"] == 0
    admin.post(f"{API}/admin/games/{gid}/pause")
    assert _kinds(db, gid).count("game_paused") == 1
    # nobody plays, trades or asks for autopilot; the lists say why
    version = _game(db, gid).version
    assert act(a, gid, "roll", version).json()["detail"]["code"] == "game_paused"
    assert admin.post(f"{API}/admin/games/{gid}/pass-turn").json()["detail"]["code"] == "game_paused"
    mine = next(x for x in a.get(f"{API}/games").json() if x["id"] == gid)
    assert mine["paused"] and not mine["my_turn"] and mine["turn_deadline"] is None
    page = a.get(f"{API}/games/{gid}").json()
    assert page["paused_at"] and page["allowed_actions"] == [] and not page["my_turn"]


def test_somebody_comes_back_and_no_time_is_lost(table, db):
    admin, gid, (a, b, _c) = table
    admin.post(f"{API}/admin/games/{gid}/pause")
    g, now = _game(db, gid), utcnow()
    g.paused_at = now - timedelta(days=5)
    db.add(AuctionRow(game_id=g.id, auction_key="a1", square="x", ends_at=g.paused_at + timedelta(hours=3), created_at=now))
    bea = next(p for p in g.participants if p.user.display_name == "Bea")
    bea.autopilot_since = g.paused_at - timedelta(days=2)
    g.prayer_until = g.paused_at + timedelta(minutes=4)
    g.state = {**g.state, "prayer": {"player": bea.engine_id, "debt": {"player": bea.engine_id, "amount": 10, "creditor": None, "reason": "tax"}, "questions": [], "status": "praying", "until": "before"}}
    db.commit()
    back = a.post(f"{API}/games/{gid}/resume").json()  # it was her turn: she gets all of its time
    assert back["paused_at"] is None and back["my_turn"] and "roll" in back["allowed_actions"]
    g = _game(db, gid)
    assert g.turn_deadline > now + timedelta(hours=1)
    assert [p.autopilot for p in g.participants] == [False, True, True]
    auction = db.scalar(select(AuctionRow).where(AuctionRow.game_id == g.id))
    assert abs(auction.ends_at - (now + timedelta(hours=3))) < timedelta(minutes=1)
    assert abs(g.prayer_until - (now + timedelta(minutes=4))) < timedelta(minutes=1)
    until = datetime.fromisoformat(g.state["prayer"]["until"].removesuffix("Z"))
    assert abs(until - g.prayer_until) < timedelta(seconds=1)  # MariaDB keeps no fractions of a second
    since = next(p for p in g.participants if p.user.display_name == "Bea").autopilot_since
    assert abs(since - (now - timedelta(days=2))) < timedelta(minutes=1)
    event = db.scalars(select(GameEvent).where(GameEvent.game_id == g.id).order_by(GameEvent.seq.desc())).first()
    assert event.kind == "game_resumed" and event.participant_id == g.participants[0].id
    # coming back to a game that goes on already changes nothing
    a.post(f"{API}/games/{gid}/resume")
    assert _kinds(db, gid).count("game_resumed") == 1


def test_turning_autopilot_off_is_coming_back(table, db):
    admin, gid, (_a, b, _c) = table
    admin.post(f"{API}/admin/games/{gid}/pause")
    assert b.post(f"{API}/games/{gid}/autopilot", json={"on": True}).json()["detail"]["code"] == "game_paused"
    assert b.post(f"{API}/games/{gid}/autopilot", json={"on": False}).json()["paused_at"] is None
    assert [p.autopilot for p in _game(db, gid).participants] == [True, False, True]


def test_who_can_resume_or_pause(table, register, db):
    admin, gid, (a, _b, _c) = table
    admin.post(f"{API}/admin/games/{gid}/pause")
    assert register("Xela").post(f"{API}/games/{gid}/resume").status_code == 403
    assert admin.post(f"{API}/admin/games/{gid}/resume").json()["paused_at"] is None
    assert all(p.autopilot for p in _game(db, gid).participants)  # nobody came back: the bank goes on
    # ending it takes it off hold; a finished game or a room cannot be paused
    admin.post(f"{API}/admin/games/{gid}/pause")
    assert admin.post(f"{API}/admin/games/{gid}/end").json()["status"] == "finished"
    assert _game(db, gid).paused_at is None
    assert admin.post(f"{API}/admin/games/{gid}/pause").status_code == 409
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    assert admin.post(f"{API}/admin/games/{room}/pause").status_code == 409


def test_everybody_is_told_but_only_while_it_is_true(table, db):
    admin, gid, (a, _b, _c) = table
    admin.post(f"{API}/admin/games/{gid}/pause")
    told = list(db.scalars(select(Notification).where(Notification.kind == "game_paused")))
    assert len(told) == 3
    told[0].status = "pending"  # one that waited for the quiet hours to end
    db.commit()
    a.post(f"{API}/games/{gid}/resume")
    db.expire_all()
    Dispatcher(notifiers={}).deliver(db, told[0])
    assert (told[0].status, told[0].last_error) == ("skipped", "resumed")
    assert db.scalar(select(func.count()).select_from(Notification).where(Notification.kind == "game_resumed")) == 2


def test_no_reminder_that_the_bank_plays_while_it_does_not(table, db):
    admin, gid, _ = table
    noon = utcnow().replace(hour=12, minute=0) + timedelta(days=8)
    admin.post(f"{API}/admin/games/{gid}/pause")
    comeback.remind(db, noon)
    assert db.scalar(select(Notification).where(Notification.kind == "autopilot_reminder")) is None


def test_an_account_deleted_meanwhile_does_not_wake_it(table, db, dice):
    admin, gid, _ = table
    admin.post(f"{API}/admin/games/{gid}/pause")
    for name, on_hold in (("Ana", True), ("Bea", False)):  # with one person left the game is over
        resign_everywhere(db, db.scalar(select(User).where(User.display_name == name)), dice)
        db.commit()
        assert (_game(db, gid).paused_at is not None) is on_hold
    assert _game(db, gid).status == "finished"


def test_the_administration_starts_a_room(register, db):
    admin, a, b = register("Admin", admin=True), register("Ana"), register("Bea")
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    assert admin.post(f"{API}/admin/games/{room}/start").json()["detail"]["code"] == "not_enough_players"
    b.post(f"{API}/games/{room}/join", json={})
    assert admin.post(f"{API}/admin/games/{room}/start").json()["status"] == "active"
    assert admin.post(f"{API}/admin/games/{room}/start").status_code == 409
    assert a.get(f"{API}/games/{room}").json()["status"] == "active"
    kinds = set(db.scalars(select(Notification.kind).where(Notification.game_id == _game(db, room).id)))
    assert kinds == {"your_turn", "game_started"}


def test_the_administration_closes_a_room_but_never_a_game(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, _c), _ = setup_game(register)
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    b.post(f"{API}/games/{room}/join", json={})
    room_id = _game(db, room).id
    assert admin.delete(f"{API}/admin/games/{gid}").status_code == 409 and _game(db, gid) is not None
    assert admin.delete(f"{API}/admin/games/{room}").status_code == 204
    assert a.get(f"{API}/games/{room}").status_code == 404 and _game(db, room) is None
    for table_ in (GameParticipant, LobbyRemoval):
        assert db.scalar(select(func.count()).select_from(table_).where(table_.game_id == room_id)) == 0
