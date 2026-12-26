"""The surprise some boards keep for the way out of jail is not told by the API."""

from .conftest import API


def test_neither_the_board_nor_the_game_tell(register):
    ana, bea = register("Ana"), register("Bea")
    board = ana.get(f"{API}/boards/boyberry").json()
    assert "encounter" not in board and board["squares"]
    g = ana.post(f"{API}/games", json={"name": "Noche", "board_id": "boyberry"}).json()
    bea.post(f"{API}/games/{g['id']}/join", json={})
    ana.post(f"{API}/games/{g['id']}/start")
    for who in (ana, bea):
        r = who.get(f"{API}/games/{g['id']}")
        assert "one_in" not in r.text and "encounter" not in r.json()["board"] and r.json()["state"]["drinks"] == []
