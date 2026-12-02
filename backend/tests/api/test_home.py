"""Home screen (#78): stats, the last day's news of your games and "O Xornal" once a day."""

from datetime import timedelta

from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game, GameEvent, GameParticipant, User

from .conftest import API
from .test_games import setup_game


def _add(db, game, participant, kind, payload, when):
    seq = (db.scalar(select(GameEvent.seq).where(GameEvent.game_id == game.id).order_by(GameEvent.seq.desc())) or 0) + 1
    db.add(GameEvent(game_id=game.id, seq=seq, turn_number=1, participant_id=participant.id, kind=kind,
                     payload={"player": participant.engine_id, **payload}, auto=False, created_at=when))
    db.flush()


def test_new_account_has_an_empty_home(register):
    data = register("Nueva").get(f"{API}/me/home").json()
    assert data["highlights"] == [] and data["games"] == {} and data["paper"] is True
    assert data["stats"]["games"]["played"] == 0


def test_highlights_are_recent_newsworthy_and_mine(register, db):
    gid, (ana, bea, _), _ = setup_game(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    seats = {p.user.display_name: p for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id == game.id))}
    a, b = seats["Ana"], seats["Bea"]
    sq = game.board_snapshot["squares"][1]["id"]
    now = utcnow()
    _add(db, game, b, "auction_won", {"square": sq, "price": 140}, now - timedelta(hours=2))
    _add(db, game, b, "paid", {"reason": "rent", "to": a.engine_id, "amount": 450, "square": sq}, now - timedelta(hours=1))
    _add(db, game, b, "paid", {"reason": "rent", "to": a.engine_id, "amount": 20, "square": sq}, now)  # small: no news
    _add(db, game, b, "built", {"square": sq, "level": 2, "cost": 100}, now)  # a house: no news
    _add(db, game, b, "bankrupt", {}, now - timedelta(hours=30))  # older than a day
    db.commit()

    data = ana.get(f"{API}/me/home").json()
    assert [h["kind"] for h in data["highlights"]] == ["paid", "auction_won"]  # newest first
    assert all(h["game"] == gid for h in data["highlights"])
    g = data["games"][gid]
    assert g["name"] == "Partida de prueba" and g["me"] == a.engine_id
    assert {p["name"] for p in g["participants"]} == {"Ana", "Bea", "Cris"}
    assert any(s["id"] == sq and s["name"]["es"] for s in g["board"]["squares"])
    # someone with no seat in that game sees none of it
    assert register("Fuera").get(f"{API}/me/home").json()["highlights"] == []


def test_paper_once_a_day(register, db):
    c = register("Ana")
    assert c.get(f"{API}/me/home").json()["paper"] is True
    assert c.post(f"{API}/me/paper-seen").status_code == 204
    assert c.get(f"{API}/me/home").json()["paper"] is False
    # the next day (in her time zone) it comes back
    user = db.scalar(select(User).where(User.display_name == "Ana"))
    user.last_paper_date = user.last_paper_date - timedelta(days=1)
    db.commit()
    assert c.get(f"{API}/me/home").json()["paper"] is True


def test_local_day_follows_the_time_zone():
    from datetime import datetime

    from ptaspoly_api.services.stats import local_today

    u = User(timezone="America/Mexico_City")
    # 03:00 UTC on 1 December is still 30 November in Mexico City
    assert str(local_today(u, datetime(2026, 12, 1, 3, 0))) == "2026-11-30"
    u.timezone = "Europe/Madrid"
    assert str(local_today(u, datetime(2026, 12, 1, 3, 0))) == "2026-12-01"
    u.timezone = "Not/AZone"
    assert str(local_today(u, datetime(2026, 12, 1, 3, 0))) == "2026-12-01"
