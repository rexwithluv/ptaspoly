"""The front page (v3): what somebody without an account can see of the boards."""

import json

from .conftest import API


def test_the_boards_without_an_account(client):
    r = client.get(f"{API}/public/boards")
    assert r.status_code == 200, r.text
    boards = r.json()
    assert [b["id"] for b in boards] == ["default", "usc"]  # the default one first
    assert {b["id"]: b["tone"] for b in boards} == {"default": "all", "usc": "all"}
    assert len(boards[0]["squares"]) == 40
    assert "Casa de la abuela" in r.text and "Cruising" not in r.text  # with the jail it starts with
    assert set(boards[0]["squares"][1]) == {"id", "type", "group", "name", "short", "price", "icon"}


def test_nothing_for_adults_and_no_cards_get_out(client):
    r = client.get(f"{API}/public/boards")
    assert "boyberry" not in r.text.lower()
    assert all(not {"decks", "jails", "jail"} & set(b) for b in r.json()), json.dumps(r.json())[:200]


def test_it_has_a_limit(client):
    codes = [client.get(f"{API}/public/boards").status_code for _ in range(61)]
    assert codes[:60] == [200] * 60 and codes[60] == 429


def test_the_rest_of_the_boards_still_need_an_account(client):
    for path in ("/boards", "/boards/default", "/boards/boyberry"):
        assert client.get(f"{API}{path}").status_code == 401
