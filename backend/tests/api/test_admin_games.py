"""Admin panel, games (#116): every game as a spectator, never the chat, and the actions on stuck games."""

from datetime import timedelta

from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Game, GameEvent, GameParticipant, Notification, SecurityEvent

from .conftest import API
from .test_games import setup_game

SECRET = "contraseña-del-wifi-9381"


def _ids(admin, which="active"):
    return [g["id"] for g in admin.get(f"{API}/admin/games", params={"filter": which}).json()["games"]]


def test_only_the_administration(register):
    gid, (a, _b, _c), _ = setup_game(register)
    for path in ("", f"/{gid}", f"/{gid}/state", f"/{gid}/events", f"/{gid}/brief"):
        assert a.get(f"{API}/admin/games{path}").status_code == 403
    for action in ("pass-turn", "end", "archive", "unarchive", "pause", "resume", "start"):
        assert a.post(f"{API}/admin/games/{gid}/{action}").status_code == 403


def test_only_the_administration_closes_rooms(register):
    a = register("Ana")
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    assert a.delete(f"{API}/admin/games/{room}").status_code == 403


def test_list_with_filters_and_counts(register):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    lobby = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    data = admin.get(f"{API}/admin/games").json()
    assert data["counts"]["active"] == 1 and data["counts"]["lobby"] == 1 and data["counts"]["stuck"] == 0
    row = data["games"][0]
    assert row["id"] == gid and row["current_player"] == "Ana" and row["round"] == 1
    assert [p["name"] for p in row["players"]] == ["Ana", "Bea", "Cris"] and row["stuck"] is None
    assert _ids(admin, "lobby") == [lobby]
    assert admin.get(f"{API}/admin/games", params={"filter": "nope"}).status_code == 422


def test_a_game_at_a_glance(register, db):
    admin = register("Admin", admin=True)
    gid, (a, b, _c), _ = setup_game(register)
    brief = admin.get(f"{API}/admin/games/{gid}/brief").json()
    assert [p["name"] for p in brief["players"] if p["current"]] == ["Ana"] and brief["started_at"]
    assert all(p["cash"] == p["worth"] and p["properties"] == 0 and p["out"] is None for p in brief["players"])
    # Cris buys a square and mortgages it; Bea resigns
    g = db.scalar(select(Game).where(Game.public_id == gid))
    cris = next(p for p in g.participants if p.user.display_name == "Cris").engine_id
    state = dict(g.state)
    square = next(iter(state["properties"]))
    state["properties"] = {**state["properties"], square: {**state["properties"][square], "owner": cris, "mortgaged": True}}
    g.state = state
    next(p for p in g.participants if p.user.display_name == "Bea").status = "left"
    db.commit()
    players = admin.get(f"{API}/admin/games/{gid}/brief").json()["players"]
    assert [p["name"] for p in players] == ["Cris", "Ana", "Bea"] and players[2]["out"] == "left"
    assert (players[0]["properties"], players[0]["mortgaged"]) == (1, 1) and players[0]["worth"] > players[0]["cash"]


def test_a_room_at_a_glance_has_no_money_yet(register):
    admin, a = register("Admin", admin=True), register("Ana")
    room = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    brief = admin.get(f"{API}/admin/games/{room}/brief").json()
    assert brief["started_at"] is None and [(p["name"], p["cash"], p["worth"]) for p in brief["players"]] == [("Ana", None, None)]


def test_stuck_games(register, db):
    admin = register("Admin", admin=True)
    gid, _, _ = setup_game(register)
    # the worker did not play an expired turn
    db.execute(update(Game).where(Game.public_id == gid).values(turn_deadline=utcnow() - timedelta(minutes=30)))
    db.commit()
    data = admin.get(f"{API}/admin/games", params={"filter": "stuck"}).json()
    assert data["counts"]["stuck"] == 1 and data["games"][0]["stuck"] == "overdue"
    summary = admin.get(f"{API}/admin/overview").json()["stuck_games"]
    assert summary == {"count": 1, "first": data["games"][0]["name"]}
    # nothing played for days, with a long turn time
    game_id = db.scalar(select(Game.id).where(Game.public_id == gid))
    old = utcnow() - timedelta(days=4)
    db.execute(update(Game).where(Game.id == game_id).values(turn_deadline=utcnow() + timedelta(days=1), started_at=old))
    db.execute(update(GameEvent).where(GameEvent.game_id == game_id).values(created_at=old))
    db.commit()
    assert admin.get(f"{API}/admin/games", params={"filter": "stuck"}).json()["games"][0]["stuck"] == "idle"
    # idle for days with its clock still running: no overdue turn, but the summary counts it too
    overview = admin.get(f"{API}/admin/overview").json()
    assert overview["stuck_games"]["count"] == 1 and overview["worker"]["overdue_turns"] == 0


def test_spectator_view_never_shows_the_chat(register):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    assert a.post(f"{API}/games/{gid}/messages", json={"text": SECRET}).status_code == 201
    for path in ("", "/state", "/events?before=2147483647&limit=500"):
        r = admin.get(f"{API}/admin/games/{gid}{path}")
        assert r.status_code == 200 and SECRET not in r.text
    game = admin.get(f"{API}/admin/games/{gid}").json()
    assert game["spectator"] and game["board"] and game["state"]
    assert game["me"] is None and game["allowed_actions"] == [] and not any(p["is_me"] for p in game["participants"])
    # and the players' chat stays closed to the administration
    assert admin.get(f"{API}/games/{gid}/messages").status_code == 404


def test_spectating_your_own_game_shows_no_private_data(register):
    admin = register("Admin", admin=True)
    gid = admin.post(f"{API}/games", json={"name": "Mía"}).json()["id"]
    b = register("Bea")
    assert b.post(f"{API}/games/{gid}/join", json={}).status_code == 200
    assert admin.post(f"{API}/games/{gid}/start").status_code == 200
    game = admin.get(f"{API}/admin/games/{gid}").json()
    assert game["me"] is None and game["allowed_actions"] == [] and game["my_turn"] is False


def test_pass_turn(register, db):
    admin = register("Admin", admin=True)
    gid, _, game = setup_game(register)
    r = admin.post(f"{API}/admin/games/{gid}/pass-turn")
    assert r.status_code == 200, r.text
    after = r.json()
    assert after["turn_number"] > game["turn_number"] and after["current_participant_id"] != game["current_participant_id"]
    db.rollback()
    ana = db.get(GameParticipant, game["current_participant_id"])
    assert ana.consecutive_timeouts == 1  # it counts as a timeout of whoever had the turn
    event = db.scalar(select(SecurityEvent).where(SecurityEvent.kind == "admin_passed_turn"))
    assert event.detail == f"game:{gid}" and event.user_id is not None


def test_end_a_game(register, db):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    r = admin.post(f"{API}/admin/games/{gid}/end")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "finished" and r.json()["winner_participant_id"]
    events = a.get(f"{API}/games/{gid}/events", params={"before": 2147483647, "limit": 5}).json()
    assert events[-1]["kind"] == "game_finished" and events[-1]["data"]["reason"] == "ended_by_admin"
    db.rollback()
    game_id = db.scalar(select(Game.id).where(Game.public_id == gid))
    assert db.scalar(select(Notification).where(Notification.game_id == game_id, Notification.kind == "game_finished"))
    assert db.scalar(select(SecurityEvent).where(SecurityEvent.kind == "admin_ended_game"))
    assert admin.post(f"{API}/admin/games/{gid}/end").status_code == 409


def test_archive_and_unarchive(register, db):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    assert admin.post(f"{API}/admin/games/{gid}/archive").json()["detail"]["code"] == "end_it_first"
    admin.post(f"{API}/admin/games/{gid}/end")
    assert gid in [g["id"] for g in a.get(f"{API}/games").json()]
    assert admin.post(f"{API}/admin/games/{gid}/archive").status_code == 200
    # out of the players' lists and the admin's usual filters, but still reachable by its link
    assert gid not in [g["id"] for g in a.get(f"{API}/games").json()]
    assert a.get(f"{API}/games/finished").json()["games"] == []
    assert gid not in _ids(admin, "finished") and _ids(admin, "archived") == [gid]
    assert a.get(f"{API}/games/{gid}").status_code == 200
    assert admin.post(f"{API}/admin/games/{gid}/unarchive").status_code == 200
    assert gid in [g["id"] for g in a.get(f"{API}/games").json()] and _ids(admin, "archived") == []
    db.rollback()
    kinds = set(db.scalars(select(SecurityEvent.kind)))
    assert {"admin_archived_game", "admin_unarchived_game"} <= kinds


def test_archiving_a_lobby_gives_it_up(register):
    admin = register("Admin", admin=True)
    a = register("Ana")
    lobby = a.post(f"{API}/games", json={"name": "Sala vacía"}).json()["id"]
    assert admin.post(f"{API}/admin/games/{lobby}/archive").json()["status"] == "abandoned"
    assert lobby not in [g["id"] for g in a.get(f"{API}/games").json()]


def _as_before_v2_20(db, gid):
    """A game saved before «autopilot after a timeout» existed: its settings do not have it."""
    g = db.scalar(select(Game).where(Game.public_id == gid))
    g.settings = {k: v for k, v in g.settings.items() if k != "autopilot_after_timeout"}
    db.commit()


def test_turn_on_autopilot_after_a_timeout_in_a_game_already_running(register, db):
    admin = register("Admin", admin=True)
    gid, (a, _b, _c), _ = setup_game(register)
    _as_before_v2_20(db, gid)
    assert a.post(f"{API}/admin/games/{gid}/autopilot-after-timeout").status_code == 403
    row = admin.get(f"{API}/admin/games").json()["games"][0]
    assert row["autopilot_after_timeout"] is False
    g = admin.post(f"{API}/admin/games/{gid}/autopilot-after-timeout").json()
    assert g["settings"]["autopilot_after_timeout"] is True
    # everyone reads it in the history, once
    kinds = [e["kind"] for e in a.get(f"{API}/games/{gid}/events").json()]
    assert kinds.count("rule_changed") == 1
    admin.post(f"{API}/admin/games/{gid}/autopilot-after-timeout")
    assert [e["kind"] for e in a.get(f"{API}/games/{gid}/events").json()].count("rule_changed") == 1
    assert db.scalar(select(SecurityEvent).where(SecurityEvent.kind == "admin_autopilot_rule")) is not None
    # and it works: the next turn that runs out puts Ana on autopilot
    admin.post(f"{API}/admin/games/{gid}/pass-turn")
    ana = next(p for p in a.get(f"{API}/games/{gid}").json()["participants"] if p["name"] == "Ana")
    assert ana["autopilot"] is True and ana["autopilot_reason"] == "timeout"


def test_turn_it_on_in_every_running_game(register, db):
    admin = register("Admin", admin=True)
    old, (a, _b, _c), _ = setup_game(register)
    _as_before_v2_20(db, old)
    new = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]  # a lobby: not touched
    assert admin.post(f"{API}/admin/games/autopilot-after-timeout").json() == {"changed": 1}
    assert admin.post(f"{API}/admin/games/autopilot-after-timeout").json() == {"changed": 0}
    lobby = db.scalar(select(Game).where(Game.public_id == new))
    assert db.scalar(select(GameEvent).where(GameEvent.game_id == lobby.id, GameEvent.kind == "rule_changed")) is None
