"""Who each game is for (#23): everyone, a little spicy, or adults only."""

import pytest
import yaml

from ptaspoly_api.services.tone import tone_of
from ptaspoly_api.settings import get_settings
from ptaspoly_engine import list_boards

from .conftest import API


def create(c, board_id="default", jail=None, public=False, **rules):
    r = c.post(f"{API}/games", json={"name": "Domingo", "board_id": board_id, "public": public,
                                     "settings": {"jail": jail, "rules": rules}})
    assert r.status_code == 201, r.text
    return r.json()


def test_every_board_and_jail_says_who_it_is_for():
    """A new board without a tone would show no label: say it in its file."""
    config = get_settings().config_dir
    for board_id in list_boards(config):
        raw = yaml.safe_load((config / "boards" / f"{board_id}.yaml").read_text(encoding="utf-8"))
        assert raw.get("tone") in ("all", "spicy", "adult"), board_id
    for jail_id, jail in yaml.safe_load((config / "jails.yaml").read_text(encoding="utf-8"))["jails"].items():
        assert jail.get("tone") in ("all", "spicy"), jail_id


@pytest.mark.parametrize("board, jail, lamps, tone", [
    ("default", None, False, "spicy"), ("default", "grandma", False, "all"), ("default", "classic", False, "all"),
    ("default", None, True, "spicy"), ("default", "grandma", True, "spicy"), ("default", "classic", True, "spicy"),
    ("usc", None, False, "all"), ("usc", "grandma", False, "all"), ("usc", "classic", False, "all"),
    ("usc", None, True, "spicy"), ("usc", "grandma", True, "spicy"),
    ("boyberry", None, False, "adult"), ("boyberry", None, True, "adult"),
    ("retired", None, False, None),
])
def test_board_jail_and_streetlights_together(board, jail, lamps, tone):
    assert tone_of(board, jail, lamps) == tone


def test_the_room_the_boards_and_the_invitation_say_it(register):
    ana = register("Ana")
    boards = {b["id"]: b for b in ana.get(f"{API}/boards").json()}
    assert {k: b["tone"] for k, b in boards.items()} == {"default": "spicy", "usc": "all", "boyberry": "adult"}
    assert [j["tone"] for j in boards["default"]["jails"]] == ["spicy", "all", "all"]
    game = create(ana, "boyberry")
    assert game["tone"] == "adult" and create(ana, jail="grandma")["tone"] == "all"
    code = ana.post(f"{API}/invitations", json={"game_id": game["id"]}).json()["code"]
    assert ana.get(f"{API}/invitations/{code}").json()["game_tone"] == "adult"


def test_hiding_what_is_for_adults(register):
    ana, bea = register("Ana"), register("Bea")
    create(ana, "boyberry", public=True)
    create(ana, "usc", public=True)

    def tones():
        return sorted(g["tone"] for g in bea.get(f"{API}/games/public").json()["games"])

    assert tones() == ["adult", "all"]
    assert bea.patch(f"{API}/me", json={"ui_prefs": {"hide_adult": True}}).json()["ui_prefs"]["hide_adult"] is True
    assert tones() == ["all"]
    # your own games stay where they were
    mine = create(bea, "boyberry")
    assert mine["id"] in [g["id"] for g in bea.get(f"{API}/games").json()]
