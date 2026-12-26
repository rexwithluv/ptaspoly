"""Profiles (v3): what your friends see of you, what they do not, and how you do against each other."""

from datetime import timedelta

from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game, GameParticipant, User

from .conftest import API
from .test_friends import _befriend, _me
from .test_games import setup_game
from .test_stats import _add


def _profile(c, user_id=None):
    r = c.get(f"{API}/friends/{user_id}/profile" if user_id else f"{API}/me/profile")
    assert r.status_code == 200, r.text
    return r.json()


def test_yours_with_a_phrase_and_a_cover(register):
    ana = register("Ana")
    first = _profile(ana)
    assert first["mine"] and first["person"]["cover"] == "vila" and first["person"]["motto"] is None
    assert first["versus"] is None and first["recent"] == [] and first["numbers"]["games"]["played"] == 0
    r = ana.patch(f"{API}/me", json={"motto": "  Tranquila,\n que esta  la gano yo. ", "cover": "ria"})
    assert r.status_code == 200 and r.json()["motto"] == "Tranquila, que esta la gano yo."
    assert _profile(ana)["person"]["cover"] == "ria"
    assert ana.patch(f"{API}/me", json={"motto": ""}).json()["motto"] is None
    r = ana.patch(f"{API}/me", json={"cover": "arcoiris"})  # one of the prizes, which she has not won
    assert r.status_code == 403 and r.json()["detail"]["code"] == "prize_not_yours"
    for bad in ({"motto": "x" * 81}, {"cover": "x" * 21}, {"profile_hidden": ["email"]}):
        assert ana.patch(f"{API}/me", json=bad).status_code == 422
    # nothing else of the account moves when it is not sent
    assert ana.patch(f"{API}/me", json={"display_name": "Ana"}).json()["cover"] == "ria"


def test_only_friends_get_in(register, db):
    ana, bea, cris = register("Ana"), register("Bea"), register("Cris")
    bea_id = _me(bea)["id"]
    unknown = ana.get(f"{API}/friends/999999/profile")
    stranger = ana.get(f"{API}/friends/{bea_id}/profile")
    assert stranger.status_code == unknown.status_code == 404 and stranger.json() == unknown.json()
    # a request is not a friendship yet
    ana.post(f"{API}/friends/requests", json={"nick": _me(bea)["username"]})
    assert ana.get(f"{API}/friends/{bea_id}/profile").status_code == 404
    fid = _befriend(bea, cris)
    seen = _profile(cris, bea_id)
    assert seen["person"]["name"] == "Bea" and "email" not in str(seen) and seen["friendship_id"] == fid and not seen["mine"]
    # and it closes when it ends, by blocking or by an admin
    assert cris.delete(f"{API}/friends/{fid}").status_code == 204
    assert cris.get(f"{API}/friends/{bea_id}/profile").status_code == 404
    _befriend(bea, cris)
    db.get(User, bea_id).disabled_at = utcnow()
    db.commit()
    assert cris.get(f"{API}/friends/{bea_id}/profile").status_code == 404


def test_hidden_parts_are_hidden_from_friends_only(register):
    ana, bea = register("Ana"), register("Bea")
    _befriend(ana, bea)
    ana.patch(f"{API}/me", json={"profile_hidden": ["games", "numbers", "games"]})
    seen = _profile(bea, _me(ana)["id"])
    assert seen["numbers"] is None and seen["recent"] is None and seen["hidden"] == []
    own = _profile(ana)
    assert own["numbers"] is not None and own["recent"] == [] and own["hidden"] == ["numbers", "games"]
    export = ana.get(f"{API}/me/export").json()["profile"]
    assert export["hidden_from_friends"] == ["games", "numbers"] and export["cover"] == "vila"


def test_versus_and_recent_games(register, db):
    gid, (ana, bea, cris), _ = setup_game(register)
    dora = register("Dora")
    _befriend(ana, bea)
    _befriend(ana, dora)
    ana_id, bea_id = _me(ana)["id"], _me(bea)["id"]
    game = db.scalar(select(Game).where(Game.public_id == gid))
    seat = {p.user.display_name: p for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id == game.id))}
    a, b, c = seat["Ana"], seat["Bea"], seat["Cris"]
    now = utcnow()

    def rent(payer, to, amount):
        _add(db, game, payer.id, "paid", {"player": payer.engine_id, "reason": "rent", "to": to.engine_id, "amount": amount}, now)

    rent(b, a, 100)
    rent(b, a, 20)
    rent(a, b, 50)
    rent(c, a, 999)  # someone else's money does not count between the two
    _add(db, game, a.id, "auction_won", {"player": a.engine_id, "square": "s01", "price": 5}, now)
    _add(db, game, c.id, "auction_won", {"player": c.engine_id, "square": "s03", "price": 5}, now)
    _add(db, game, c.id, "bankrupt", {"player": c.engine_id, "creditor": b.engine_id}, now)
    _add(db, game, b.id, "bankrupt", {"player": b.engine_id, "creditor": a.engine_id}, now)
    db.commit()
    v = _profile(ana, bea_id)["versus"]
    assert v == {"games": 1, "finished": 0, "you": {"won": 0, "rent": 120, "auctions": 1, "ruined": 1},
                 "them": {"won": 0, "rent": 50, "auctions": 0, "ruined": 0}}
    mirror = _profile(bea, ana_id)["versus"]
    assert mirror["you"] == v["them"] and mirror["them"] == v["you"]
    assert _profile(ana, _me(dora)["id"])["versus"] is None  # never sat together

    c.status = "bankrupt"
    game.status, game.winner_participant_id, game.finished_at = "finished", b.id, now + timedelta(minutes=1)
    _add(db, game, b.id, "game_finished", {"player": b.engine_id, "net_worth": {a.engine_id: 900, b.engine_id: 1200}}, now)
    db.commit()
    assert _profile(ana, bea_id)["versus"]["them"]["won"] == 1
    mine = _profile(ana)["recent"][0]
    assert (mine["result"], mine["place"], mine["players"], mine["id"], mine["name"]) == ("played", 2, 3, gid, game.name)
    assert _profile(ana, bea_id)["recent"][0]["result"] == "won"
    ruined = _profile(cris)
    assert ruined["recent"][0]["result"] == "bankrupt" and ruined["numbers"]["bankruptcies"] == 1
    # Dora was not in that game: she sees how it went, not what it was called nor a way in
    seen = _profile(dora, ana_id)["recent"][0]
    assert seen["id"] is None and seen["name"] is None and seen["board"]["es"] and seen["place"] == 2
