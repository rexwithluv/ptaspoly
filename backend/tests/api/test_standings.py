"""How a finished game ended (v3): everybody's place, whatever the end, and in games from before too."""

from sqlalchemy import select

from ptaspoly_api.models import Game, GameEvent

from .conftest import API
from .test_games import act, setup_game


def _give(db, gid, **changes):
    """Change what each player has, by position: `_give(db, gid, cash=[900, 300, 1500])`."""
    game = db.scalar(select(Game).where(Game.public_id == gid))
    state = {**game.state, "players": [dict(p) for p in game.state["players"]]}
    for field, values in changes.items():
        for player, value in zip(state["players"], values, strict=True):
            player[field] = value
    game.state = state
    db.commit()


def _table(client, gid):
    g = client.get(f"{API}/games/{gid}").json()
    names = {p["id"]: p["name"] for p in g["participants"]}
    s = g["standings"]
    return s, [(r["place"], names[r["participant_id"]], r["worth"], r["out"]) for r in s["rows"]]


def test_none_while_it_is_played(register):
    gid, (a, _b, _c), _ = setup_game(register)
    assert "standings" not in a.get(f"{API}/games/{gid}").json()


def test_the_last_to_leave_is_second(register):
    gid, (a, b, c), g = setup_game(register)
    assert act(b, gid, "resign", g["version"]).status_code == 200
    assert act(c, gid, "resign", a.get(f"{API}/games/{gid}").json()["version"]).status_code == 200
    for who in (a, b):  # the same for whoever lost
        s, rows = _table(who, gid)
        assert s["reason"] == "last_standing"
        assert rows == [(1, "Ana", 1500, None), (2, "Cris", 0, "resigned"), (3, "Bea", 0, "resigned")]


def test_ended_by_the_administration(register, db):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    _give(db, gid, cash=[900, 300, 1500])
    assert admin.post(f"{API}/admin/games/{gid}/end").status_code == 200
    s, rows = _table(a, gid)
    assert s["reason"] == "ended_by_admin"
    assert rows == [(1, "Cris", 1500, None), (2, "Ana", 900, None), (3, "Bea", 300, None)]


def test_the_same_money_is_the_same_place(register, db):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    _give(db, gid, cash=[700, 1500, 700])
    assert admin.post(f"{API}/admin/games/{gid}/end").status_code == 200
    assert [(place, worth) for place, _, worth, _ in _table(a, gid)[1]] == [(1, 1500), (2, 700), (2, 700)]


def test_the_limit_of_rounds(register, dice, db):
    gid, players, g = setup_game(register, {"rules": {"max_rounds": 1}})
    _give(db, gid, cash=[1000, 2000, 1500])
    for who in players:
        dice.queue = [(1, 2)]
        g = act(who, gid, "roll", who.get(f"{API}/games/{gid}").json()["version"]).json()["game"]
        if "decline" in g["allowed_actions"]:
            g = act(who, gid, "decline", g["version"]).json()["game"]
        assert act(who, gid, "end_turn", g["version"]).status_code == 200
    s, rows = _table(players[0], gid)
    assert s["reason"] == "max_rounds"
    assert [name for _, name, _, _ in rows][0] == "Bea" and [r[0] for r in rows] == [1, 2, 3]


def test_a_game_whose_events_are_gone(register, db):
    """Old games keep their last state for ever, but their history can be trimmed: there is still a table."""
    gid, (a, b, c), g = setup_game(register)
    act(b, gid, "resign", g["version"])
    act(c, gid, "resign", a.get(f"{API}/games/{gid}").json()["version"])
    game_id = db.scalar(select(Game.id).where(Game.public_id == gid))
    for event in db.scalars(select(GameEvent).where(GameEvent.game_id == game_id)):
        db.delete(event)
    db.commit()
    s, rows = _table(a, gid)
    assert s["reason"] is None and rows[0][1] == "Ana" and {r[3] for r in rows[1:]} == {"bankrupt"}
