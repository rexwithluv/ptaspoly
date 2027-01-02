from datetime import timedelta

import pytest
from sqlalchemy import func, select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import AccessRequest, Game, GameParticipant, Notification, TradeOfferRow, User
from ptaspoly_api.notifications.base import Delivery
from ptaspoly_api.notifications.dispatcher import Dispatcher
from ptaspoly_api.services.games import GameSettings, run_timeouts, send_reminders

from .conftest import API, PASSWORD, FakeNotifier, ScriptedDice


def setup_game(register, settings=None, board=None):
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    game = a.post(f"{API}/games", json={"name": "Partida de prueba", "settings": settings or {}, "board_id": board}).json()
    gid = game["id"]
    assert b.post(f"{API}/games/{gid}/join", json={"piece": None if board else "empanada"}).status_code == 200
    assert c.post(f"{API}/games/{gid}/join", json={}).status_code == 200
    r = a.post(f"{API}/games/{gid}/start")
    assert r.status_code == 200, r.text
    return gid, (a, b, c), r.json()


def act(client, gid, type_, version, square=None):
    return client.post(f"{API}/games/{gid}/actions", json={"type": type_, "version": version, "square": square})


def test_lobby_rules(register):
    a, b = register("Ana"), register("Bea")
    gid = a.post(f"{API}/games", json={"name": "X"}).json()["id"]
    assert b.post(f"{API}/games/{gid}/start").status_code == 403
    assert a.post(f"{API}/games/{gid}/start").json()["detail"]["code"] == "not_enough_players"
    assert b.post(f"{API}/games/{gid}/join", json={"piece": "octopus"}).json()["detail"]["code"] == "piece_unavailable"
    assert b.post(f"{API}/games/{gid}/join", json={}).status_code == 200
    assert b.post(f"{API}/games/{gid}/join", json={}).status_code == 409


def test_full_turn_flow(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    assert game["status"] == "active" and game["my_turn"]
    assert set(game["allowed_actions"]) >= {"roll", "resign"}
    # B cannot act on A's turn
    assert act(b, gid, "roll", game["version"]).status_code == 422
    dice.queue = [(2, 4)]  # -> s03, free
    r = act(a, gid, "roll", game["version"])
    assert r.status_code == 200, r.text
    g = r.json()["game"]
    assert g["state"]["phase"] == "awaiting_buy"
    assert "decks" in g["state"] and "order" not in g["state"]["decks"]["chance"]  # deck order hidden
    # stale version rejected
    assert act(a, gid, "buy", game["version"]).status_code == 409
    g = act(a, gid, "buy", g["version"]).json()["game"]
    g = act(a, gid, "end_turn", g["version"]).json()["game"]
    assert not g["my_turn"]
    state_b = b.get(f"{API}/games/{gid}/state").json()
    assert state_b["my_turn"]
    # polling: 304 when nothing changed
    assert b.get(f"{API}/games/{gid}/state", params={"since": state_b["activity"]}).status_code == 304
    events = b.get(f"{API}/games/{gid}/events").json()
    kinds = [e["kind"] for e in events]
    assert kinds[:2] == ["game_started", "turn_started"]
    assert "bought" in kinds and kinds[-1] == "turn_started"
    # your_turn notifications queued for Ana (turn 1) and Bea (turn 2), game_started for the rest
    notes = db.scalars(select(Notification)).all()
    assert sum(n.kind == "your_turn" for n in notes) == 2
    assert sum(n.kind == "game_started" for n in notes) == 2
    # my games list shows Bea's turn first
    listing = b.get(f"{API}/games").json()
    assert listing[0]["id"] == gid and listing[0]["my_turn"]


def test_outsider_cannot_see_running_game(register, app):
    gid, _, _ = setup_game(register)
    outsider = register("Dora")
    assert outsider.get(f"{API}/games/{gid}").status_code == 404


def test_timeout_autoplays_and_marks_dormant(register, db):
    # games from before «automático al pasarse el turno» (it is off for them): dormant, as always
    gid, (a, b, c), _ = setup_game(
        register, {"dormant_after_timeouts": 1, "dormant_timeout_minutes": 30, "autopilot_after_timeout": False}
    )
    game = db.scalar(select(Game).where(Game.public_id == gid))
    game.turn_deadline = utcnow() - timedelta(minutes=1)
    db.commit()
    dice = ScriptedDice()
    dice.queue = [(2, 4)]
    assert run_timeouts(db, dice) == 1
    db.expire_all()
    game = db.scalar(select(Game).where(Game.public_id == gid))
    ana = next(p for p in game.participants if p.user.display_name == "Ana")
    assert ana.status == "dormant" and ana.consecutive_timeouts == 1
    assert game.current_participant_id != ana.id
    assert game.state["properties"]["s03"]["owner"] is None  # did not buy
    events = a.get(f"{API}/games/{gid}/events").json()
    assert any(e["kind"] == "turn_timed_out" and e["auto"] for e in events)
    # Ana's next turn would use the short timeout; acting wakes her up
    assert run_timeouts(db, dice) == 0


def test_reminders(register, db):
    gid, _, _ = setup_game(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    game.reminder_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert send_reminders(db) == 1
    assert db.scalar(select(Notification).where(Notification.kind == "turn_reminder"))
    assert send_reminders(db) == 0


@pytest.mark.parametrize("left, said", [(4, "unos 4 min"), (15, "unos 15 min"), (70, "unas 1 h"), (360, "unas 6 h")])
def test_a_reminder_says_the_time_there_is(register, db, left, said):
    """With fifteen minutes a turn («Muy rápida»), «unas 1 h» would be a lie."""
    gid, _, _ = setup_game(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    game.reminder_at, game.turn_deadline = utcnow() - timedelta(seconds=1), utcnow() + timedelta(minutes=left)
    db.commit()
    send_reminders(db)
    note = db.scalar(select(Notification).where(Notification.kind == "turn_reminder"))
    assert said in Dispatcher(notifiers={}).build_message(note, db.get(User, note.user_id)).body


def test_dispatcher_push_then_email_fallback(register, db, app):
    gid, (a, b, c), _ = setup_game(register)
    # Ana has a push subscription; Bea and Cris do not (and their e-mail is unverified)
    from ptaspoly_api.models import PushSubscription, User

    ana = db.scalar(select(User).where(User.display_name == "Ana"))
    bea = db.scalar(select(User).where(User.display_name == "Bea"))
    bea.email_verified_at = utcnow()
    db.add(PushSubscription(user_id=ana.id, endpoint="https://fcm.googleapis.com/x", endpoint_hash="h",
                            p256dh="k" * 20, auth="a" * 10))
    db.commit()
    push, email = FakeNotifier("push"), FakeNotifier("email")
    Dispatcher(notifiers={"push": push, "email": email}).process_pending(db)
    notes = {(n.user_id, n.kind): n for n in db.scalars(select(Notification))}
    assert notes[(ana.id, "your_turn")].channel_used == "push"
    assert notes[(bea.id, "game_started")].channel_used == "email"
    cris_started = next(n for (uid, k), n in notes.items() if k == "game_started" and uid not in (ana.id, bea.id))
    assert cris_started.status == "skipped"  # unverified e-mail, no push
    assert "«Partida de prueba»" in push.sent[0][1].body


def test_dispatcher_removes_expired_subscription_and_retries(register, db):
    register("Ana")
    from ptaspoly_api.models import PushSubscription, User
    from ptaspoly_api.notifications.dispatcher import enqueue

    ana = db.scalar(select(User))
    db.add(PushSubscription(user_id=ana.id, endpoint="https://fcm.googleapis.com/x", endpoint_hash="h",
                            p256dh="k" * 20, auth="a" * 10))
    enqueue(db, ana.id, "your_turn", {"game_name": "X", "game_public_id": "abc"}, "k1")
    db.commit()
    Dispatcher(notifiers={"push": FakeNotifier("push", Delivery.PERMANENT_FAILURE)}).process_pending(db)
    assert db.scalar(select(PushSubscription)) is None
    enqueue(db, ana.id, "your_turn", {"game_name": "X", "game_public_id": "abc"}, "k2")
    db.add(PushSubscription(user_id=ana.id, endpoint="https://fcm.googleapis.com/y", endpoint_hash="h2",
                            p256dh="k" * 20, auth="a" * 10))
    db.commit()
    Dispatcher(notifiers={"push": FakeNotifier("push", Delivery.RETRY)}).process_pending(db)
    note = db.scalar(select(Notification).where(Notification.dedup_key == "k2"))
    assert note.status == "pending" and note.attempts == 1 and note.next_attempt_at > utcnow()


def test_resign_and_finish(register, db):
    gid, (a, b, c), g = setup_game(register)
    assert act(b, gid, "resign", g["version"]).status_code == 200
    g = a.get(f"{API}/games/{gid}/state").json()
    assert act(c, gid, "resign", g["version"]).status_code == 200
    g = a.get(f"{API}/games/{gid}").json()
    assert g["status"] == "finished"
    winner = next(p for p in g["participants"] if p["id"] == g["winner_participant_id"])
    assert winner["name"] == "Ana"
    assert db.scalar(select(Notification).where(Notification.kind == "game_finished"))


def test_push_subscription_endpoint_allowlist(register):
    c = register("Ana")
    keys = {"p256dh": "B" * 80, "auth": "A" * 16}
    r = c.post(f"{API}/push/subscriptions", json={"endpoint": "http://169.254.169.254/latest", "keys": keys})
    assert r.json()["detail"]["code"] == "push_endpoint_not_allowed"
    r = c.post(f"{API}/push/subscriptions", json={"endpoint": "https://web.push.apple.com/abc", "keys": keys})
    assert r.status_code == 201


def test_export_and_delete_account(register, db):
    gid, (a, b, c), g = setup_game(register)
    export = b.get(f"{API}/me/export")
    assert export.status_code == 200 and export.json()["profile"]["display_name"] == "Bea"
    # everything the privacy policy lists is in the export, settings included
    assert {"interface_preferences", "timezone", "quiet_hours", "away_until"} <= set(export.json()["profile"])
    assert b.request("DELETE", f"{API}/me", json={"password": "mala"}).status_code == 403
    assert b.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code == 204
    g = a.get(f"{API}/games/{gid}").json()
    retired = [p for p in g["participants"] if p["name"] == "Cuenta borrada"]
    assert len(retired) == 1 and retired[0]["status"] == "left"
    assert db.scalar(select(GameParticipant).where(GameParticipant.user_id.is_(None)))


def test_deleting_the_account_erases_trade_notes_and_the_access_request(register, db):
    gid, (a, b, _), g = setup_game(register)
    seat = {p["name"]: p["id"] for p in g["participants"]}
    game = db.scalar(select(Game).where(Game.public_id == gid))
    for who, other in (("Bea", "Ana"), ("Ana", "Bea")):
        db.add(TradeOfferRow(public_id=f"offer-{who}", game_id=game.id, from_participant_id=seat[who],
                             to_participant_id=seat[other], payload={"give_cash": 5}, note=f"soy {who}",
                             expires_at=utcnow() + timedelta(days=1)))
    db.add(AccessRequest(email="bea@example.com", display_name="Bea", status="approved", decided_at=utcnow()))
    db.commit()
    mine = b.get(f"{API}/me/export").json()["games"][0]["my_trade_offers"]
    assert [o["note"] for o in mine] == ["soy Bea"]
    assert b.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code == 204
    db.rollback()
    notes = {o.public_id: o.note for o in db.scalars(select(TradeOfferRow))}
    assert notes == {"offer-Bea": None, "offer-Ana": "soy Ana"}
    assert db.scalar(select(AccessRequest)) is None


def test_notification_preferences(register):
    c = register("Ana")
    prefs = c.get(f"{API}/me/notifications").json()["preferences"]
    assert all(p["enabled"] for p in prefs if p["channel"] == "push")
    assert {"channel": "email", "kind": "auction_opened", "enabled": False} in prefs
    r = c.put(f"{API}/me/notifications", json={"preferences": [
        {"channel": "email", "kind": "your_turn", "enabled": False}]})
    assert {"channel": "email", "kind": "your_turn", "enabled": False} in r.json()["preferences"]


def test_legal_documents(client):
    r = client.get(f"{API}/legal/privacy", params={"locale": "gl"})
    assert r.status_code == 200 and r.json()["version"] == 8  # 2: retention periods (#36); 3: full data list; 4: @nick and pronouns (#74); 5: waiting list and 18+ (#27); 6: chat images (#253), reports and blocks (#130); 7: profiles (v3); 8: reminders, friends, backups, logs


def test_autopilot_plays_my_turns_without_leaving(register, db, dice):
    gid, (a, b, c), game = setup_game(register, {"dormant_after_timeouts": 1})
    r = a.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    assert r.status_code == 200, r.text
    me = next(p for p in r.json()["participants"] if p["is_me"])
    assert me["autopilot"]
    # Ana's running turn is due right away
    db.rollback()
    g = db.scalar(select(Game).where(Game.public_id == gid))
    assert g.turn_deadline <= utcnow() + timedelta(seconds=1)
    # the worker plays it at once: Ana is not marked dormant, and her next turns are due at once too
    assert run_timeouts(db, dice, now=utcnow() + timedelta(seconds=1)) == 1
    ana = next(p for p in g.participants if p.user and p.user.display_name == "Ana")
    db.refresh(ana)
    assert ana.status == "active" and ana.consecutive_timeouts == 0
    # turning it off restores the normal timeout on her turn
    r = a.post(f"{API}/games/{gid}/autopilot", json={"on": False})
    assert not next(p for p in r.json()["participants"] if p["is_me"])["autopilot"]


def test_a_turn_that_runs_out_turns_autopilot_on(register, db, dice):
    # new games: once a turn runs out, the bank keeps playing for that player, quickly
    gid, (a, b, c), game = setup_game(register)
    assert game["settings"]["autopilot_after_timeout"] is True
    g = db.scalar(select(Game).where(Game.public_id == gid))
    first = g.current_participant_id
    g.turn_deadline = utcnow() - timedelta(minutes=1)
    db.commit()
    assert run_timeouts(db, dice) == 1
    db.expire_all()
    g = db.scalar(select(Game).where(Game.public_id == gid))
    late = next(p for p in g.participants if p.id == first)
    assert late.autopilot and late.status == "active" and late.consecutive_timeouts == 1
    who = {"Ana": a, "Bea": b, "Cris": c}[late.user.display_name]
    # the page says why, and the games list shows it at a glance
    me = next(p for p in who.get(f"{API}/games/{gid}").json()["participants"] if p["is_me"])
    assert me["autopilot"] and me["autopilot_reason"] == "timeout"
    assert next(r for r in who.get(f"{API}/games").json() if r["id"] == gid)["autopilot"] is True
    # turned off by hand, and on again by hand: now it is because they asked
    who.post(f"{API}/games/{gid}/autopilot", json={"on": False})
    r = who.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    assert next(p for p in r.json()["participants"] if p["is_me"])["autopilot_reason"] == "asked"


def test_gifts_when_the_room_allows_them(register):
    gid, (a, _b, _c), game = setup_game(register, {"rules": {"two_sided_trades": False}})
    assert game["state"]["rules"]["two_sided_trades"] is False
    bea = next(p for p in game["participants"] if p["name"] == "Bea")
    r = a.post(f"{API}/games/{gid}/trades", json={"to": bea["id"], "give": {"cash": 50}})
    assert r.status_code == 201, r.text


def test_new_games_want_trades_from_both_sides(register):
    gid, (a, b, _c), game = setup_game(register)
    assert game["state"]["rules"]["two_sided_trades"] is True
    bea = next(p for p in game["participants"] if p["name"] == "Bea")
    r = a.post(f"{API}/games/{gid}/trades", json={"to": bea["id"], "give": {"cash": 50}})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "trade_one_sided"
    r = a.post(f"{API}/games/{gid}/trades", json={"to": bea["id"], "give": {"cash": 50}, "receive": {"cash": 10}})
    assert r.status_code == 201, r.text


def test_nothing_reaches_you_from_a_game_on_autopilot_but_its_end(register, db, dice):
    from ptaspoly_api.notifications.dispatcher import enqueue

    gid, (a, _b, _c), _ = setup_game(register)
    a.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    db.rollback()
    g = db.scalar(select(Game).where(Game.public_id == gid))
    ana = next(p for p in g.participants if p.user and p.user.display_name == "Ana")
    before = db.scalar(select(func.max(Notification.id))) or 0
    # her turns come and go without a «your turn», and auctions or trades say nothing either
    for _ in range(4):
        run_timeouts(db, dice, now=utcnow() + timedelta(seconds=1))
        db.commit()
    for kind in ("auction_opened", "trade_offer"):
        assert enqueue(db, ana.user_id, kind, {}, f"{kind}:test:{ana.id}", g.id) is None
    db.commit()
    kinds = set(db.scalars(select(Notification.kind).where(
        Notification.user_id == ana.user_id, Notification.game_id == g.id, Notification.id > before)))
    assert not kinds & {"your_turn", "turn_reminder", "auction_opened", "trade_offer"}
    # the end of the game does reach her, and everything does again once she plays herself
    assert enqueue(db, ana.user_id, "game_finished", {}, f"game_finished:test:{ana.id}", g.id) is not None
    db.rollback()  # let go of the rows before the API touches them (MariaDB would wait on the lock)
    assert a.post(f"{API}/games/{gid}/autopilot", json={"on": False}).status_code == 200
    db.rollback()
    assert enqueue(db, ana.user_id, "trade_offer", {}, f"trade_offer:test2:{ana.id}", g.id) is not None
    db.rollback()


def test_old_games_keep_their_timeouts(register, db):
    # a game stored before the setting existed reads it as off
    gid, _, _ = setup_game(register)
    g = db.scalar(select(Game).where(Game.public_id == gid))
    g.settings = {k: v for k, v in g.settings.items() if k != "autopilot_after_timeout"}
    db.commit()
    assert GameSettings.model_validate(g.settings).autopilot_after_timeout is False


def test_autopilot_needs_a_running_game(register):
    gid, (a, _, _), _ = setup_game(register)
    lobby = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    assert a.post(f"{API}/games/{lobby}/autopilot", json={"on": True}).status_code == 409
    outsider = register("Dora")
    assert outsider.post(f"{API}/games/{gid}/autopilot", json={"on": True}).status_code == 403


def test_boards_to_choose_from(register, dice):
    a = register("Ana")
    boards = a.get(f"{API}/boards").json()
    ids = [b["id"] for b in boards]
    assert ids[0] == "default" and "usc" in ids
    # Tui is gone (retired in v1.10.0): no new games on it
    assert "tui" not in ids
    assert a.post(f"{API}/games", json={"name": "En Tui", "board_id": "tui"}).status_code == 400
    usc = next(b for b in boards if b["id"] == "usc")
    assert usc["size"] == 40 and len(usc["squares"]) == 40 and usc["price_min"] < usc["price_max"]
    # each board has its picture for the little boards
    assert usc["emblem"] == "cap" and boards[0]["emblem"] == "church"
    # a game on another board uses that board's squares and cards
    b = register("Bea")
    gid = a.post(f"{API}/games", json={"name": "Na USC", "board_id": "usc"}).json()["id"]
    b.post(f"{API}/games/{gid}/join", json={})
    game = a.post(f"{API}/games/{gid}/start").json()
    assert game["board"]["id"] == "usc"
    assert game["board"]["squares"][0]["name"]["es"] == "Matrícula"
    # the USC's own decks and voice (#109): Botellón for chance, Becas for community, «revisión» in the texts
    assert game["board"]["decks"]["chance"]["name"]["es"] == "Botellón"
    assert game["board"]["decks"]["community"]["name"]["es"] == "Becas"
    assert game["board"]["voice"] == "usc"
    # its row in the games list carries the board's emblem
    row = next(r for r in a.get(f"{API}/games").json() if r["id"] == gid)
    assert row["board_emblem"] == "cap"


def test_board_preview(register, client):
    # «Tableros»: a board in full before playing, only with an account
    assert client.get(f"{API}/boards/usc").status_code == 401
    a = register("Ana")
    board = a.get(f"{API}/boards/usc").json()
    assert board["id"] == "usc" and board["default"] is False and len(board["squares"]) == 40
    street = next(s for s in board["squares"] if s["type"] == "street")
    assert street["price"] and len(street["rents"]) == 6 and street["group"]
    assert {g["id"] for g in board["groups"]} >= {street["group"]}
    # every card of each deck, in alphabetical order (never the order of a deck)
    for deck in board["decks"].values():
        texts = [c["text"]["es"] for c in deck["cards"]]
        assert texts and texts == sorted(texts)
    assert a.get(f"{API}/boards/default").json()["default"] is True
    # retired boards and boards that do not exist are not shown
    for missing in ("tui", "nope", ".hidden"):
        r = a.get(f"{API}/boards/{missing}")
        assert r.status_code == 404, missing
        assert r.json()["detail"]["code"] == "board_not_found"
    assert a.get(f"{API}/boards/..%2Fsecret").status_code == 404


def test_games_list_says_your_money_place_and_board_colours(register, dice):
    gid, (a, b, c), game = setup_game(register)
    rows = {r["id"]: r for r in a.get(f"{API}/games").json()}
    row = rows[gid]
    assert row["my_cash"] == 1500 and row["players_in"] == 3
    assert 1 <= row["my_rank"] <= 3
    assert row["board_colors"] and all(col.startswith("#") for col in row["board_colors"])
    lobby = a.post(f"{API}/games", json={"name": "Sala"}).json()["id"]
    rows = {r["id"]: r for r in a.get(f"{API}/games").json()}
    assert rows[lobby]["my_cash"] is None and rows[lobby]["my_rank"] is None
