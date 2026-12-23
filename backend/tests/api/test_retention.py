"""Data retention (issue #36): each rule removes only what it should, and games stay intact."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import (
    Game,
    GameMessage,
    GameParticipant,
    Notification,
    RateLimitHit,
    SecurityEvent,
    User,
    UserSession,
)
from ptaspoly_api.services import retention
from ptaspoly_api.services.integrity import check_games
from ptaspoly_api.settings import get_settings

from .conftest import API
from .test_games import act, setup_game

OLD = timedelta(days=400)


@pytest.fixture
def smtp(monkeypatch):
    monkeypatch.setenv("PTASPOLY_SMTP_HOST", "smtp.example.com")
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


def _age(db, model, cond, *columns, by=OLD):
    db.execute(update(model).where(cond).values({c: utcnow() - by for c in columns}))
    db.commit()


def _count(db, model, *where):
    return db.scalar(select(func.count()).select_from(model).where(*where))


def _game(db, gid):
    return db.scalar(select(Game).where(Game.public_id == gid))


def test_old_sent_notifications_go_but_pending_ones_stay(register, db):
    gid, (a, b, c), game = setup_game(register)
    db.rollback()
    assert _count(db, Notification) > 0
    first = db.scalar(select(Notification.id).order_by(Notification.id))
    db.execute(update(Notification).values(status="sent", created_at=utcnow() - timedelta(days=31)))
    db.execute(update(Notification).where(Notification.id == first).values(status="pending"))
    db.commit()
    removed = retention.purge(db)
    db.commit()
    assert removed["notifications"] > 0
    assert [n.id for n in db.scalars(select(Notification))] == [first]


def test_expired_sessions_security_log_and_rate_limits(register, db):
    register("Ana")
    db.rollback()
    db.add(RateLimitHit(bucket="x", created_at=utcnow() - timedelta(days=2)))
    db.add(RateLimitHit(bucket="y", created_at=utcnow()))
    db.add(UserSession(user_id=db.scalar(select(User.id)), token_hash="old", expires_at=utcnow() - timedelta(days=1),
                       created_at=utcnow() - OLD, last_used_at=utcnow() - OLD))
    db.commit()
    _age(db, SecurityEvent, SecurityEvent.kind == "login", "created_at")
    events = _count(db, SecurityEvent)
    retention.purge(db)
    db.commit()
    assert "x" not in set(db.scalars(select(RateLimitHit.bucket))) and "y" in set(db.scalars(select(RateLimitHit.bucket)))
    assert _count(db, UserSession) == 1  # the live one
    assert _count(db, SecurityEvent) == events  # "registered" is recent; only old ones go


def test_abandoned_lobbies_are_deleted_but_not_live_ones(register, db):
    a, b = register("Ana"), register("Bea")
    old = a.post(f"{API}/games", json={"name": "Vieja"}).json()["id"]
    chatty = a.post(f"{API}/games", json={"name": "Charlando"}).json()["id"]
    joined = a.post(f"{API}/games", json={"name": "Alguien entró"}).json()["id"]
    fresh = a.post(f"{API}/games", json={"name": "Nueva"}).json()["id"]
    assert a.post(f"{API}/games/{old}/messages", json={"text": "¿alguien?"}).status_code == 201
    db.rollback()
    for gid in (old, chatty, joined):
        g = _game(db, gid)
        _age(db, Game, Game.id == g.id, "created_at")
        _age(db, GameParticipant, GameParticipant.game_id == g.id, "joined_at")
        _age(db, GameMessage, GameMessage.game_id == g.id, "created_at")
    assert a.post(f"{API}/games/{chatty}/messages", json={"text": "seguimos"}).status_code == 201
    assert b.post(f"{API}/games/{joined}/join", json={}).status_code == 200
    db.rollback()
    removed = retention.purge(db)
    db.commit()
    assert removed["lobbies"] == 1
    left = set(db.scalars(select(Game.public_id)))
    assert left == {chatty, joined, fresh}
    assert _count(db, GameMessage, GameMessage.text == "¿alguien?") == 0


def test_started_and_finished_games_are_never_deleted(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    dice.queue = [(2, 4)]
    g = act(a, gid, "roll", game["version"]).json()["game"]
    db.rollback()
    g = _game(db, gid)
    _age(db, Game, Game.id == g.id, "created_at", "started_at")
    _age(db, GameParticipant, GameParticipant.game_id == g.id, "joined_at")
    for status in ("active", "finished", "abandoned"):
        db.execute(update(Game).where(Game.id == g.id).values(status=status))
        db.commit()
        assert retention.purge(db)["lobbies"] == 0
        db.commit()
    db.execute(update(Game).where(Game.id == g.id).values(status="active"))
    db.commit()
    assert check_games(db) == (1, [])


def test_unverified_accounts_need_email_to_be_purged(register, db):
    """Without SMTP nobody can verify: no account is ever deleted for being unverified."""
    register("Ana")
    db.rollback()
    _age(db, User, User.id > 0, "created_at")
    assert retention.purge(db)["unverified_accounts"] == 0
    assert _count(db, User) == 1


def test_unverified_accounts_without_games_go_after_a_week(register, smtp, db):
    lurker, player = register("Lurker"), register("Pili")
    register("Vera")  # verifies her e-mail below
    register("Ad", admin=True)
    gid = player.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    assert gid
    db.rollback()
    db.execute(update(User).where(User.display_name == "Vera").values(email_verified_at=utcnow()))
    _age(db, User, User.id > 0, "created_at", by=timedelta(days=8))
    _age(db, Game, Game.id > 0, "created_at", by=timedelta(days=1))  # the room itself is recent
    removed = retention.purge(db)
    db.commit()
    assert removed["unverified_accounts"] == 1
    assert {u.display_name for u in db.scalars(select(User))} == {"Vera", "Pili", "Ad"}
    assert lurker.get(f"{API}/me").status_code == 401  # its sessions are gone too
    assert player.get(f"{API}/me").status_code == 200


def test_recent_unverified_accounts_stay(register, smtp, db):
    register("Nueva")
    db.rollback()
    _age(db, User, User.id > 0, "created_at", by=timedelta(days=6))
    assert retention.purge(db)["unverified_accounts"] == 0


def test_privacy_policy_shows_the_configured_periods(client):
    for locale in ("es", "gl"):
        text = client.get(f"{API}/legal/privacy", params={"locale": locale}).json()["markdown"]
        s = get_settings()
        for days in (s.retention_notification_days, s.retention_lobby_days, s.retention_unverified_days,
                     s.retention_security_days, s.session_days, s.retention_chat_image_days,
                     s.retention_report_days):
            assert f"{days} d" in text, (locale, days)
        assert "{" not in text
