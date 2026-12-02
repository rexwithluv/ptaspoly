"""In a game, look-alike colours are replaced for whoever sits later (issue #75)."""

from ptaspoly_api.services.colors import MIN_DISTANCE, PLAYER_PALETTE, distance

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
