"""Home screen (v3): who is in the square, "O Xornal" and its reactions."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game, GameEvent, GameParticipant, NewsReaction, User

from .conftest import API, PASSWORD
from .test_friends import _befriend, _me
from .test_games import setup_game


def _add(db, game, participant, kind, payload, when):
    seq = (db.scalar(select(GameEvent.seq).where(GameEvent.game_id == game.id).order_by(GameEvent.seq.desc())) or 0) + 1
    e = GameEvent(game_id=game.id, seq=seq, turn_number=1, participant_id=participant.id, kind=kind,
                  payload={"player": participant.engine_id, **payload}, auto=False, created_at=when)
    db.add(e)
    db.flush()
    return e


def _home(c):
    r = c.get(f"{API}/me/plaza")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def table(register, db):
    """Ana, Bea and Cris at a table (Ana's turn); Dora is a friend of Bea's and plays nowhere."""
    gid, (ana, bea, cris), _ = setup_game(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    seats = {p.user.display_name: p for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id == game.id))}
    dora = register("Dora")
    _befriend(bea, dora)
    return {"game": game, "ana": ana, "bea": bea, "cris": cris, "dora": dora,
            "a": seats["Ana"], "b": seats["Bea"], "c": seats["Cris"], "sq": game.board_snapshot["squares"][1]["id"]}


def test_new_account_has_an_empty_home(register):
    assert _home(register("Nueva")) == {"started": False, "plaza": {"people": [], "more": 0}, "news": [], "almost": []}


def test_news_of_your_games(table, db):
    game, a, b, sq, now = table["game"], table["a"], table["b"], table["sq"], utcnow()
    _add(db, game, b, "paid", {"reason": "rent", "to": a.engine_id, "amount": 450, "square": sq}, now - timedelta(hours=1))
    _add(db, game, b, "auction_won", {"square": sq, "price": 140}, now - timedelta(hours=2))
    _add(db, game, b, "auction_won", {"square": sq, "price": 150}, now - timedelta(hours=3))  # one auction is enough
    _add(db, game, b, "built", {"square": sq, "level": 5, "cost": 100}, now - timedelta(hours=30))
    _add(db, game, b, "paid", {"reason": "rent", "to": a.engine_id, "amount": 20, "square": sq}, now)  # small: no news
    _add(db, game, b, "paid", {"reason": "tax", "to": None, "amount": 900}, now)  # not a rent
    _add(db, game, b, "built", {"square": sq, "level": 2, "cost": 100}, now)  # a house: no news
    _add(db, game, b, "bankrupt", {}, now - timedelta(days=4))  # too old
    db.commit()
    news = _home(table["ana"])["news"]
    # the biggest story opens the paper, then the latest first
    assert [(n["kind"], n["amount"]) for n in news] == [("built", 0), ("paid", 450), ("auction_won", 140)]
    lead, rent, _ = news
    assert lead["who"]["name"] == "Bea" and not lead["who"]["me"] and lead["square"]["es"]
    assert lead["game"] == {"id": game.public_id, "name": "Partida de prueba"}
    assert rent["who"]["me"] and rent["other"]["name"] == "Bea"  # it is about who collects
    assert "uid" not in str(news)


def test_of_a_friend_elsewhere_only_what_they_did(table, db, register):
    game, a, b, sq, now = table["game"], table["a"], table["b"], table["sq"], utcnow()
    _add(db, game, a, "paid", {"reason": "rent", "to": b.engine_id, "amount": 700, "square": sq}, now)
    _add(db, game, b, "paid", {"reason": "rent", "to": a.engine_id, "amount": 800, "square": sq}, now)  # Ana's, not Bea's
    _add(db, game, b, "auction_won", {"square": sq, "price": 140}, now)
    _add(db, game, a, "bankrupt", {"creditor": b.engine_id}, now)
    db.commit()
    seen = _home(table["dora"])
    assert [(n["kind"], n["amount"]) for n in seen["news"]] == [("paid", 700)]
    n = seen["news"][0]
    assert n["who"]["name"] == "Bea" and n["game"] is None and n["other"] is None
    assert "Ana" not in str(seen) and game.public_id not in str(seen) and "Partida de prueba" not in str(seen)
    assert [(p["name"], p["says"], p["waits"], p["shared"]) for p in seen["plaza"]["people"]] == [("Bea", "paid", None, None)]
    # hiding her games takes her out of the paper; so does not being a friend
    table["bea"].patch(f"{API}/me", json={"profile_hidden": ["games"]})
    seen = _home(table["dora"])
    assert seen["news"] == [] and seen["plaza"]["people"][0]["says"] is None
    assert _home(register("Fuera"))["news"] == []


def test_who_is_in_the_square(table, db, register):
    ana, bea = table["ana"], table["bea"]
    people = _home(ana)["plaza"]["people"]
    assert {p["name"] for p in people} == {"Bea", "Cris"}  # the table, friends or not
    assert all(p["waits"]["name"] == "Partida de prueba" and not p["friend"] and "email" not in p for p in people)
    # for Bea nobody waits; Dora, a friend who plays nowhere, comes last
    people = _home(bea)["plaza"]["people"]
    assert [p["waits"] for p in people] == [None] * 3 and people[-1]["name"] == "Dora" and people[-1]["friend"]
    # on autopilot the bank plays: nobody waits for Ana
    ana.post(f"{API}/games/{table['game'].public_id}/autopilot", json={"on": True})
    assert all(p["waits"] is None and p["shared"] for p in _home(ana)["plaza"]["people"])
    # five at most, the rest in a number; the one who came by last goes first
    db.rollback()
    for i in range(4):
        friend = register(f"Amiga{i}")
        _befriend(bea, friend)
        db.get(User, _me(friend)["id"]).last_seen_at = utcnow() + timedelta(minutes=i)
        db.commit()  # each time: MariaDB keeps showing an open transaction the accounts there were when it began
    plaza = _home(bea)["plaza"]
    assert [p["name"] for p in plaza["people"]][2:] == ["Amiga3", "Amiga2", "Amiga1"] and plaza["more"] == 2


def test_someone_blocked_is_not_in_the_square(table):
    assert table["ana"].post(f"{API}/friends/blocks", json={"nick": _me(table["cris"])["username"]}).status_code == 201
    assert [p["name"] for p in _home(table["ana"])["plaza"]["people"]] == ["Bea"]


def test_reactions(table, db, register):
    game, a, b, sq, now = table["game"], table["a"], table["b"], table["sq"], utcnow()
    built = _add(db, game, b, "built", {"square": sq, "level": 5, "cost": 100}, now)
    house = _add(db, game, b, "built", {"square": sq, "level": 1, "cost": 100}, now)
    gone = _add(db, game, b, "resigned", {}, now)
    hers = _add(db, game, a, "bankrupt", {}, now)
    db.commit()
    ids = {"built": built.id, "house": house.id, "gone": gone.id, "hers": hers.id}

    def put(c, what, kind):
        return c.put(f"{API}/me/news/{ids[what]}/reaction", json={"kind": kind})

    assert put(table["ana"], "built", "viva").json() == {"viva": 1, "jaja": 0, "pesame": 0, "mine": "viva"}
    assert put(table["dora"], "built", "viva").json()["viva"] == 2  # a friend reads it too
    # one each: another one replaces it, none takes it off
    assert put(table["ana"], "built", "jaja").json() == {"viva": 1, "jaja": 1, "pesame": 0, "mine": "jaja"}
    assert _home(table["dora"])["news"][0]["reactions"] == {"viva": 1, "jaja": 1, "pesame": 0, "mine": "viva"}
    assert put(table["ana"], "built", None).json() == {"viva": 1, "jaja": 0, "pesame": 0, "mine": None}
    # not your own, not what is no news, not what you cannot read, nothing made up
    assert put(table["bea"], "built", "viva").status_code == 404
    assert put(table["ana"], "house", "viva").status_code == 404
    assert put(table["dora"], "gone", "viva").status_code == 404  # only told at the table
    assert put(table["dora"], "hers", "viva").status_code == 404  # Ana is no friend of hers
    assert put(register("Fuera"), "built", "viva").status_code == 404
    assert put(table["ana"], "built", "odio").status_code == 422
    table["bea"].patch(f"{API}/me", json={"profile_hidden": ["games"]})
    assert put(table["dora"], "built", "pesame").status_code == 404

    # in the export, and gone with the account
    assert [r["reaction"] for r in table["dora"].get(f"{API}/me/export").json()["news_reactions"]] == ["viva"]
    assert table["dora"].request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code == 204
    db.rollback()
    assert db.scalar(select(func.count()).select_from(NewsReaction)) == 0


def test_an_app_from_before_v3_still_opens_its_home_screen(register):
    """The phone keeps the old app until it reloads: with anything missing here, its home screen breaks."""
    old = register("Ana").get(f"{API}/me/home").json()
    assert set(old) == {"stats", "highlights", "games", "paper"}
    assert (old["highlights"], old["games"], old["paper"]) == ([], {}, False)
    assert {"games", "rent"} <= set(old["stats"])
