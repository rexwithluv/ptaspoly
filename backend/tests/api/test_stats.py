"""Your own numbers (#78, #79)."""

from datetime import timedelta

from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Friendship, Game, GameEvent, GameParticipant, User

from .conftest import API
from .test_games import setup_game


def test_no_games_yet(register):
    data = register("Nueva").get(f"{API}/me/stats").json()
    assert data == {"games": {"played": 0, "active": 0, "finished": 0, "won": 0},
                    "rent": {"total": 0, "week": 0}, "best_square": None, "top_rent": 0, "bankruptcies": 0, "on_time_streak": 0}


def _add(db, game, participant_id, kind, payload, when, turn=1):
    seq = (db.scalar(select(GameEvent.seq).where(GameEvent.game_id == game.id).order_by(GameEvent.seq.desc())) or 0) + 1
    db.add(GameEvent(game_id=game.id, seq=seq, turn_number=turn, participant_id=participant_id, kind=kind,
                     payload=payload, auto=False, created_at=when))
    db.flush()


def test_rent_best_square_and_streak(register, db):
    gid, (ana, bea, _), _ = setup_game(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    seats = {p.user.display_name: p for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id == game.id))}
    a, b = seats["Ana"], seats["Bea"]
    square = game.board_snapshot["squares"][1]["id"]
    other = game.board_snapshot["squares"][3]["id"]
    now = utcnow()
    rent = lambda amount, sq, when: _add(db, game, b.id, "paid", {"player": b.engine_id, "reason": "rent", "to": a.engine_id, "amount": amount, "square": sq}, when)  # noqa: E731
    rent(100, square, now - timedelta(days=10))
    rent(60, other, now - timedelta(hours=2))
    rent(30, square, now - timedelta(hours=1))
    # tax paid by Ana and rent between others do not count
    _add(db, game, a.id, "paid", {"player": a.engine_id, "reason": "tax", "to": None, "amount": 200, "square": None}, now)
    # Ana: one turn ran out, then three on time
    t0 = now - timedelta(days=3)
    _add(db, game, a.id, "turn_started", {"player": a.engine_id}, t0, turn=101)
    _add(db, game, a.id, "turn_timed_out", {"player": a.engine_id}, t0 + timedelta(minutes=1), turn=101)
    for i in range(3):
        _add(db, game, a.id, "turn_started", {"player": a.engine_id}, t0 + timedelta(hours=i + 1), turn=102 + i)
    db.commit()

    data = ana.get(f"{API}/me/stats").json()
    assert data["games"] == {"played": 1, "active": 1, "finished": 0, "won": 0}
    assert data["rent"] == {"total": 190, "week": 90}
    assert data["best_square"]["amount"] == 130 and data["best_square"]["name"]["es"]
    assert data["top_rent"] == 100
    assert data["on_time_streak"] >= 3  # plus any turn of hers already over in the real game

    bea_data = bea.get(f"{API}/me/stats").json()
    assert bea_data["rent"]["total"] == 0


def test_wins_count(register, db):
    gid, (ana, _, _), _ = setup_game(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    ana_id = db.scalar(select(User.id).where(User.display_name == "Ana"))
    winner = db.scalar(select(GameParticipant).where(GameParticipant.game_id == game.id, GameParticipant.user_id == ana_id))
    game.status, game.winner_participant_id = "finished", winner.id
    db.commit()
    assert ana.get(f"{API}/me/stats").json()["games"] == {"played": 1, "active": 0, "finished": 1, "won": 1}


def test_all_the_numbers(register, db):
    """By subject, for you and for your friends, unless you hide them (v3)."""
    from ptaspoly_api.services.achievements import read_games

    empty = register("Nadie").get(f"{API}/me/numbers").json()["numbers"]
    assert empty["games"]["played"] == 0 and empty["luck"]["sums"] == [0] * 11

    gid, (ana, bea, cris), _ = setup_game(register)
    for _ in range(12):
        for client in (ana, bea, cris):
            game = client.get(f"{API}/games/{gid}").json()
            if "roll" in (game.get("allowed_actions") or []):
                client.post(f"{API}/games/{gid}/actions", json={"type": "roll", "version": game["version"]})
    while read_games(db):
        db.commit()
    db.commit()
    rolls = db.scalars(select(GameEvent).join(Game).where(Game.public_id == gid, GameEvent.kind == "dice_rolled")).all()
    assert rolls
    got = 0
    for client in (ana, bea, cris):
        data = client.get(f"{API}/me/numbers").json()
        luck = data["numbers"]["luck"]
        assert data["mine"] and sum(luck["sums"]) == luck["rolls"]
        got += luck["rolls"]
    assert got == len(rolls)

    ids = {n: db.scalar(select(User.id).where(User.display_name == n)) for n in ("Ana", "Bea")}
    assert bea.get(f"{API}/friends/{ids['Ana']}/numbers").status_code == 404  # not friends
    db.add(Friendship(user_a=min(ids.values()), user_b=max(ids.values()), requested_by=ids["Ana"], accepted_at=utcnow()))
    db.commit()
    theirs = bea.get(f"{API}/friends/{ids['Ana']}/numbers").json()
    assert theirs["name"] == "Ana" and not theirs["mine"]
    assert theirs["numbers"] == ana.get(f"{API}/me/numbers").json()["numbers"]
    ana.patch(f"{API}/me", json={"profile_hidden": ["numbers"]})
    assert bea.get(f"{API}/friends/{ids['Ana']}/numbers").status_code == 404
