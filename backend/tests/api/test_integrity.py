"""check-games: the pre-release check that every saved game still loads and plays."""

from sqlalchemy import select

from ptaspoly_api import cli
from ptaspoly_api.models import Game
from ptaspoly_api.services.integrity import check_games

from .conftest import API
from .test_games import act, setup_game


def test_healthy_games_pass(register, dice, db, capsys):
    a = register("Lola")
    a.post(f"{API}/games", json={"name": "Sala"})  # a lobby
    gid, (a, b, c), game = setup_game(register)
    dice.queue = [(2, 4)]  # -> s03, for sale
    g = act(a, gid, "roll", game["version"]).json()["game"]
    g = act(a, gid, "decline", g["version"]).json()["game"]  # opens a sealed auction
    assert g["state"]["auctions"]
    db.rollback()
    checked, problems = check_games(db)
    assert checked == 2 and problems == []
    assert cli.check_games() == 0
    assert "OK: 2 games" in capsys.readouterr().out


def _corrupt(db, gid, change):
    game = db.scalar(select(Game).where(Game.public_id == gid))
    state = dict(game.state)
    change(state)
    game.state = state
    db.commit()


def test_broken_state_is_reported(register, db, capsys):
    gid, _, _ = setup_game(register)
    db.rollback()

    def negative_cash(s):
        s["players"] = [dict(p) for p in s["players"]]
        s["players"][0]["cash"] = -5

    _corrupt(db, gid, negative_cash)
    _, problems = check_games(db)
    assert [p.game for p in problems] == [gid]
    assert "negative cash" in problems[0].problem
    assert cli.check_games() == 1
    assert "would break" in capsys.readouterr().err


def test_state_that_no_longer_loads_is_reported(register, db):
    gid, _, _ = setup_game(register)
    db.rollback()
    _corrupt(db, gid, lambda s: s.pop("players"))
    _, problems = check_games(db)
    assert len(problems) == 1 and problems[0].problem.startswith("state does not load: players")


def test_auction_rows_must_match_the_state(register, dice, db):
    gid, (a, _, _), game = setup_game(register)
    dice.queue = [(2, 4)]
    g = act(a, gid, "roll", game["version"]).json()["game"]
    act(a, gid, "decline", g["version"])
    db.rollback()
    _corrupt(db, gid, lambda s: s.update(auctions={}))
    _, problems = check_games(db)
    assert any("open auctions do not match" in p.problem for p in problems)
