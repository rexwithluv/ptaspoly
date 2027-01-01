"""Reminders that the game is still here (services/comeback.py)."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from ptaspoly_api.models import Game, GameParticipant, Notification, PushSubscription, User
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services import comeback

from .conftest import API, FakeNotifier
from .test_games import setup_game

NOW = datetime(2027, 1, 20, 12, 0)  # 13:00 in Madrid


def _user(db, name="Ana"):
    return db.scalar(select(User).where(User.display_name == name))


def _away_since(db, days):
    """Everybody signed up, and was last here, that long ago."""
    then = NOW - timedelta(days=days)
    db.execute(update(User).values(created_at=then, last_seen_at=then))
    db.commit()


def _notes(db, kind):
    return list(db.scalars(select(Notification).where(Notification.kind == kind).order_by(Notification.id)))


@pytest.fixture
def on_autopilot(register, db):
    """Ana's game, on autopilot for eight days; everybody was here today."""
    gid, (a, *_), _ = setup_game(register)
    a.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    seat = db.scalar(select(GameParticipant).where(GameParticipant.user_id == _user(db).id))
    assert seat.autopilot_since is not None
    seat.autopilot_since = NOW - timedelta(days=8)
    db.commit()
    return gid, a, seat


def test_no_game_for_a_while_three_times_and_then_silence(register, db):
    register("Ana")
    _away_since(db, 13)
    assert comeback.remind(db, NOW) == 0
    days = [d for d in range(0, 200) if comeback.remind(db, NOW + timedelta(days=d))]
    assert [13 + d for d in days] == [14, 45, 90]
    variants = [n.payload["variant"] for n in _notes(db, "come_back")]
    assert len(set(variants)) == 3  # each time other words
    message = Dispatcher(notifiers={}).build_message(_notes(db, "come_back")[0], _user(db))
    assert message.url.endswith("/games/new") and "come_back" not in message.title + message.body


def test_after_a_long_silence_only_one_goes(register, db):
    register("Ana")
    _away_since(db, 300)
    assert comeback.remind(db, NOW) == 1
    assert comeback.remind(db, NOW + timedelta(days=30)) == 0


@pytest.mark.parametrize("change", [
    {"last_seen_at": NOW - timedelta(days=1)},
    {"away_until": NOW + timedelta(days=3)},
    {"disabled_at": NOW},
    {"nudged_at": NOW - timedelta(days=3)},
    {"timezone": "Asia/Tokyo"},  # nine in the evening there
])
def test_who_is_left_in_peace(register, db, change):
    register("Ana")
    _away_since(db, 20)
    db.execute(update(User).values(**change))
    db.commit()
    assert comeback.remind(db, NOW) == 0


def test_somebody_with_a_game_or_a_room_has_one(register, db):
    setup_game(register)
    _away_since(db, 20)
    assert comeback.remind(db, NOW) == 0
    db.execute(update(Game).values(status="finished", finished_at=NOW - timedelta(days=5)))
    db.commit()
    assert comeback.remind(db, NOW) == 0  # it ended the other day
    assert comeback.remind(db, NOW + timedelta(days=10)) == 3


def test_a_game_on_autopilot_for_days(on_autopilot, db):
    gid, a, seat = on_autopilot
    assert comeback.remind(db, NOW) == 1
    assert comeback.remind(db, NOW + timedelta(days=8)) == 0
    assert comeback.remind(db, NOW + timedelta(days=14)) == 1  # day 22
    note = _notes(db, "autopilot_reminder")[0]
    message = Dispatcher(notifiers={}).build_message(note, _user(db))
    assert message.url.endswith(f"/games/{gid}") and note.payload["game_name"] in message.body
    a.post(f"{API}/games/{gid}/autopilot", json={"on": False})
    db.rollback()  # a new snapshot (MariaDB)
    db.refresh(seat)
    assert seat.autopilot_since is None


@pytest.mark.parametrize("back", [True, False])
def test_it_does_not_go_out_if_they_came_back_meanwhile(on_autopilot, db, back):
    gid, a, seat = on_autopilot
    seat.autopilot_since = NOW - timedelta(days=50)  # the last one, which may go by e-mail
    db.commit()
    comeback.remind(db, NOW)
    if back:
        a.post(f"{API}/games/{gid}/autopilot", json={"on": False})
    db.rollback()
    note = _notes(db, "autopilot_reminder")[0]
    _user(db).email_verified_at = NOW
    email = FakeNotifier("email")
    Dispatcher(notifiers={"email": email}).deliver(db, note)
    assert (note.status, len(email.sent)) == (("skipped", 0) if back else ("sent", 1))


@pytest.mark.parametrize("days,by_email", [(20, False), (50, False), (95, True)])
def test_only_the_last_one_may_go_by_email(register, db, days, by_email):
    register("Ana")
    _away_since(db, days)
    _user(db).email_verified_at = NOW
    comeback.remind(db, NOW)
    email = FakeNotifier("email")
    note = _notes(db, "come_back")[0]
    Dispatcher(notifiers={"email": email}).deliver(db, note)
    assert (note.status, len(email.sent)) == (("sent", 1) if by_email else ("skipped", 0))


def test_the_last_one_goes_by_email_only_if_it_reaches_no_device(register, db):
    register("Ana")
    _away_since(db, 95)
    user = _user(db)
    user.email_verified_at = NOW
    db.add(PushSubscription(user_id=user.id, endpoint="https://push.example/1", endpoint_hash="x", p256dh="k", auth="a"))
    comeback.remind(db, NOW)
    push, email = FakeNotifier("push"), FakeNotifier("email")
    Dispatcher(notifiers={"push": push, "email": email}).deliver(db, _notes(db, "come_back")[0])
    assert (len(push.sent), len(email.sent)) == (1, 0)
