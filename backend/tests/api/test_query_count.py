"""The screens that list things ask the database the same number of questions however long the list is.

A query per game or per person goes unnoticed with two of them and makes the screen slow with fifty.
"""

from contextlib import contextmanager

from sqlalchemy import event, inspect

from ptaspoly_api.db import Base, get_engine, utcnow
from ptaspoly_api.models import Friendship, User, UserBlock

from .conftest import API

LISTS = ("/me/plaza", "/me/home", "/me/stats", "/me/profile", "/me/numbers", "/me/achievements", "/games", "/games/finished", "/games/public", "/friends", "/admin/games")


@contextmanager
def counted():
    statements = []

    def note(conn, cursor, statement, *_):
        statements.append(statement)

    event.listen(get_engine(), "before_cursor_execute", note)
    try:
        yield statements
    finally:
        event.remove(get_engine(), "before_cursor_execute", note)


def ask(client) -> dict[str, int]:
    out = {}
    for path in LISTS:
        with counted() as statements:
            r = client.get(API + path)
        assert r.status_code == 200, (path, r.text)
        out[path] = len(statements)
    return out


def add_games(a, b, n):
    """Per round: one running, one over and one public room of somebody else."""
    for i in range(n):
        for over in (False, True):
            gid = a.post(f"{API}/games", json={"name": f"P{i}"}).json()["id"]
            assert b.post(f"{API}/games/{gid}/join", json={}).status_code == 200
            game = a.post(f"{API}/games/{gid}/start").json()
            assert b.post(f"{API}/games/{gid}/messages", json={"text": "Ola"}).status_code in (200, 201)
            if over:
                r = b.post(f"{API}/games/{gid}/actions", json={"type": "resign", "version": game["version"]})
                assert r.json()["game"]["status"] == "finished", r.text
        assert b.post(f"{API}/games", json={"name": f"Sala {i}", "public": True}).status_code == 201


def add_people(db, me, tag, n):
    """Per round: a friend, a request received and somebody blocked."""
    for i in range(n * 3):
        u = User(email=f"{tag}{i}@example.test", password_hash="x", display_name=f"{tag} {i}", username=f"{tag}{i}")
        db.add(u)
        db.flush()
        if i % 3 == 2:
            db.add(UserBlock(blocker_id=me, blocked_id=u.id))
        else:
            db.add(Friendship(user_a=min(me, u.id), user_b=max(me, u.id), requested_by=u.id,
                              accepted_at=utcnow() if i % 3 else None))
    db.commit()


def test_a_longer_list_does_not_ask_more(register, db):
    a, b = register("Ana"), register("Bea")
    me = a.get(f"{API}/me").json()["id"]
    db.get(User, me).is_admin = True
    db.commit()
    add_games(a, b, 1)
    add_people(db, me, "uno", 1)
    ask(a)  # the first visit makes your friend code
    few = ask(a)
    add_games(a, b, 4)
    add_people(db, me, "dous", 4)
    assert ask(a) == few

    # and what they say is right: one new message from Bea in each game
    games = a.get(f"{API}/games").json()
    assert len(games) == 10 and all(g["unread_messages"] == 1 for g in games)
    friends = a.get(f"{API}/friends").json()
    assert (len(friends["friends"]), len(friends["received"]), len(friends["blocked"])) == (5, 5, 5)


def test_blocked_people_do_not_count_as_unread(register, db):
    a, b = register("Ana"), register("Bea")
    add_games(a, b, 1)
    db.add(UserBlock(blocker_id=a.get(f"{API}/me").json()["id"], blocked_id=b.get(f"{API}/me").json()["id"]))
    db.commit()
    assert [g["unread_messages"] for g in a.get(f"{API}/games").json()] == [0, 0]


def test_no_index_repeats_another(db_reset):
    """An index on the first columns of another one only makes every write a little slower."""
    repeated = []
    found = inspect(get_engine())
    for table in Base.metadata.tables:
        indexes = {(i["name"], tuple(i["column_names"])) for i in found.get_indexes(table)}
        indexes |= {(u["name"] or "unique", tuple(u["column_names"])) for u in found.get_unique_constraints(table)}
        repeated += [f"{table}: {name}" for name, cols in indexes for _, other in indexes
                     if len(other) > len(cols) and other[:len(cols)] == cols]
    assert repeated == []
