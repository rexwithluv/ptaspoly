"""In a game, look-alike colours are replaced for whoever sits later (issue #75), and bots never take anyone's (#449)."""

from types import SimpleNamespace

from ptaspoly_api.services.colors import MIN_DISTANCE, PLAYER_PALETTE, distance
from ptaspoly_api.services.games import player_colors

from .conftest import API
from .test_games import setup_game


def test_look_alike_colours_are_replaced(register):
    # red and green: different for most people, nearly the same with deuteranopia
    gid, (a, b, c), _ = setup_game(register)
    a.patch(f"{API}/me", json={"avatar_color": "#b13027"})
    b.patch(f"{API}/me", json={"avatar_color": "#3b7a2a"})
    c.patch(f"{API}/me", json={"avatar_color": "#b33228"})  # almost Ana's red
    players = sorted(a.get(f"{API}/games/{gid}").json()["participants"], key=lambda p: p["seat"])
    colors = [p["color"] for p in players]
    for i, x in enumerate(colors):
        for y in colors[i + 1:]:
            assert distance(x, y) >= MIN_DISTANCE, colors
    assert colors[0] in {"#b13027", "#3b7a2a", "#b33228"}  # whoever sits first keeps theirs
    assert any(col in PLAYER_PALETTE for col in colors)


def _table(*seats: str | None):
    """A table in seat order: each person's colour, or None for a bot."""
    return SimpleNamespace(board_id="default", participants=[
        SimpleNamespace(id=i, seat=i, piece="crab", is_bot=c is None, user=SimpleNamespace(avatar_color=c) if c else None)
        for i, c in enumerate(seats)
    ])


def test_a_bot_never_takes_the_colour_of_a_person():
    first, second = PLAYER_PALETTE[:2]
    colors = player_colors(_table(None, None, first, second))  # the bots sit first
    assert (colors[2], colors[3]) == (first, second)
    assert all(distance(colors[bot], colors[p]) >= MIN_DISTANCE for bot in (0, 1) for p in (2, 3))
    assert colors[0] != colors[1]


def test_whoever_chose_no_colour_does_not_take_a_chosen_one():
    colors = player_colors(_table("#366c29", PLAYER_PALETTE[0]))  # the first one never changed the default
    assert colors[1] == PLAYER_PALETTE[0]
    assert distance(colors[0], colors[1]) >= MIN_DISTANCE


def test_between_two_people_with_the_same_colour_the_seat_decides():
    colors = player_colors(_table(None, PLAYER_PALETTE[0], PLAYER_PALETTE[0]))
    assert colors[1] == PLAYER_PALETTE[0] and len(set(colors.values())) == 3
