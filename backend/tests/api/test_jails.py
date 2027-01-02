"""The jail of each game (#294): Cruising unless whoever creates it picks another one. Only words and pictures."""

import pytest
from sqlalchemy import update

from ptaspoly_api.models import Game
from ptaspoly_api.settings import get_settings
from ptaspoly_engine import list_jails, load_board, with_jail

from .conftest import API


def create(c, **settings):
    board = settings.pop("board_id", "default")
    return c.post(f"{API}/games", json={"name": "Domingo", "board_id": board, "settings": settings})


def corners(board):
    return [next(s for s in board["squares"] if s["type"] == t) for t in ("jail", "go_to_jail")]


def test_the_boards_say_which_jails_they_have(register):
    boards = {b["id"]: b for b in register("Ana").get(f"{API}/boards").json()}
    assert [j["id"] for j in boards["default"]["jails"]] == [None, "grandma", "classic"]
    assert boards["default"]["jails"][0]["name"]["es"] == "Cruising"
    assert boards["usc"]["jails"][0]["name"]["es"] == "Revisión" and len(boards["usc"]["jails"]) == 3
    assert [j["id"] for j in boards["boyberry"]["jails"]] == [None]  # always its own


def test_a_game_with_another_jail_and_its_rematch(register, db):
    c = register("Ana")
    usual = create(c).json()["board"]
    assert usual["jail"] is None and corners(usual)[0]["short"]["es"] == "Cruising"
    game = create(c, jail="grandma").json()
    board = game["board"]
    assert board["jail"] == "grandma" and game["settings"]["jail"] == "grandma"
    assert [s["icon"] for s in corners(board)] == ["pot", "cutlery"]
    assert not [s for s in board["squares"] if "Cruising" in str(s)]
    db.execute(update(Game).where(Game.public_id == game["id"]).values(status="finished"))
    db.commit()
    again = c.post(f"{API}/games/{game['id']}/rematch").json()
    assert again["board"]["jail"] == "grandma"


@pytest.mark.parametrize("jail, board_id", [("nope", "default"), ("grandma", "boyberry")])
def test_a_jail_the_board_does_not_have(register, jail, board_id):
    r = create(register("Ana"), jail=jail, board_id=board_id)
    assert r.status_code == 400 and "unknown_jail" in r.text


@pytest.mark.parametrize("board_id", ["default", "usc"])
def test_only_words_and_pictures_change(board_id):
    config = get_settings().config_dir
    board = load_board(config, board_id)
    looks = {"squares": {"__all__": {"name", "short", "icon"}}, "decks": {"__all__": {"cards": {"__all__": {"text", "alt"}}}}, "jail": True}
    jails = list_jails(config, board_id)
    assert set(jails) == {"grandma", "classic"}
    for jail_id, jail in jails.items():
        other = with_jail(board, jail_id, jail)
        assert other.model_dump(exclude=looks) == board.model_dump(exclude=looks)
        changed = [c.id for d in board.decks.values() for c, n in zip(d.cards, other.decks[d.id].cards, strict=True) if c.text != n.text]
        assert len(changed) == 4  # one that sends you there and one that gets you out, in each deck
        assert type(other).model_validate(other.model_dump()) == other


def test_what_each_board_starts_with(register):
    """«Nueva partida» comes with each board's own (#444, #445), and only the form: a game made without
    saying the jail nor the rules is as always."""
    c = register("Ana")
    boards = {b["id"]: b for b in c.get(f"{API}/boards").json()}
    assert {k: b["starts"] for k, b in boards.items()} == {
        "default": {"jail": "grandma", "divine_pardon": True, "streetlights": False},
        "usc": {"jail": None, "divine_pardon": True, "streetlights": False},
        "boyberry": {"jail": None, "divine_pardon": True, "streetlights": True},
    }
    for b in boards.values():  # never one that the board does not have
        assert b["starts"]["jail"] in [j["id"] for j in b["jails"]]
    game = create(c).json()
    assert game["board"]["jail"] is None and game["tone"] == "spicy"
    assert not game["settings"]["rules"]["divine_pardon"] and "starts" not in game["board"]


def test_a_board_is_shown_with_the_jail_it_starts_with(register):
    c = register("Ana")
    shown = c.get(f"{API}/boards/default").json()
    assert shown["jail"] == "grandma" and shown["tone"] == "all" and corners(shown)[0]["icon"] == "pot"
    assert c.get(f"{API}/boards/usc").json()["jail"] is None
    assert c.get(f"{API}/boards/boyberry").json()["tone"] == "adult"


def test_the_rematch_of_a_game_with_cruising_keeps_it(register, db):
    c = register("Ana")
    game = create(c).json()
    db.execute(update(Game).where(Game.public_id == game["id"]).values(status="finished"))
    db.commit()
    again = c.post(f"{API}/games/{game['id']}/rematch").json()
    assert again["board"]["jail"] is None and again["tone"] == "spicy"


@pytest.mark.parametrize("minutes, given, hours", [(15, {}, 1), (60, {}, 12), (15, {"auction_hours": 5}, 5)])
def test_in_a_very_fast_game_an_auction_waits_an_hour(register, minutes, given, hours):
    game = create(register("Ana"), turn_timeout_minutes=minutes, **given).json()
    assert game["settings"]["auction_hours"] == hours
