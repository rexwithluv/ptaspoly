"""Bots (#250): seats the server plays. Added and removed in the room by its creator, played by the
worker, never notified, and nowhere among people (friends, stats)."""

from datetime import timedelta

from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import (
    AuctionBid,
    AuctionRow,
    Game,
    GameEvent,
    GameParticipant,
    LobbyRemoval,
    Notification,
)
from ptaspoly_api.services import bots, trades
from ptaspoly_api.services.bot_names import BOT_NAMES
from ptaspoly_api.services.games import game_state, run_timeouts

from .conftest import API


def _room(client, settings=None):
    r = client.post(f"{API}/games", json={"name": "Con bots", "settings": settings or {}})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _bots(game):
    return [p for p in game["participants"] if p["is_bot"]]


def test_the_creator_adds_and_removes_bots_in_the_room(register, db):
    a, b = register("Ana"), register("Bea")
    gid = _room(a, {"max_players": 3})
    assert b.post(f"{API}/games/{gid}/join", json={}).status_code == 200
    # only the creator
    r = b.post(f"{API}/games/{gid}/bots")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "only_creator_can_add_bots"
    r = a.post(f"{API}/games/{gid}/bots")
    assert r.status_code == 201, r.text
    (bot,) = _bots(r.json())
    assert bot["name"] in BOT_NAMES and bot["address"] == BOT_NAMES[bot["name"]]
    assert bot["piece"] not in {p["piece"] for p in r.json()["participants"] if not p["is_bot"]}
    assert bot["is_me"] is False and bot["is_creator"] is False and bot["username"] is None
    # with a free seat only
    r = a.post(f"{API}/games/{gid}/bots")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "game_full"
    # everyone in the room sees it
    assert _bots(b.get(f"{API}/games/{gid}").json()) == [{**bot, "is_me": False}]
    # removing it: only the creator, and it leaves no ban behind
    assert b.post(f"{API}/games/{gid}/participants/{bot['id']}/remove").status_code == 403
    assert a.post(f"{API}/games/{gid}/participants/{bot['id']}/remove").status_code == 204
    assert _bots(a.get(f"{API}/games/{gid}").json()) == []
    assert db.scalar(select(LobbyRemoval)) is None
    # two bots never share a name
    assert b.post(f"{API}/games/{gid}/leave").status_code == 204
    names = {_bots(a.post(f"{API}/games/{gid}/bots").json())[-1]["name"] for _ in range(2)}
    assert len(names) == 2
    # only in the room
    assert a.post(f"{API}/games/{gid}/start").status_code == 200
    r = a.post(f"{API}/games/{gid}/bots")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "game_already_started"
    bot_id = _bots(a.get(f"{API}/games/{gid}").json())[0]["id"]
    assert a.post(f"{API}/games/{gid}/participants/{bot_id}/remove").status_code == 409


def test_bots_asked_for_with_the_new_game_or_the_rematch(register, db):
    a = register("Ana")
    r = a.post(f"{API}/games", json={"name": "Con dos", "bots": 2})
    assert r.status_code == 201, r.text
    first = _bots(r.json())
    assert len(first) == 2 and len({b["name"] for b in first}) == 2 and len({b["piece"] for b in r.json()["participants"]}) == 3
    # more than there are seats: nothing is created
    assert a.post(f"{API}/games", json={"name": "Llena", "bots": 3, "settings": {"max_players": 3}}).status_code == 409
    assert a.post(f"{API}/games", json={"name": "Muchos", "bots": 6}).status_code == 422
    db.rollback()
    assert db.scalar(select(Game).where(Game.name.in_(["Llena", "Muchos"]))) is None
    # the rematch: one of the bots of before and two new ones
    old = r.json()["id"]
    db.execute(update(Game).where(Game.public_id == old).values(status="finished"))
    db.commit()
    r = a.post(f"{API}/games/{old}/rematch", json={"name": "Otra", "invite": [first[0]["id"]], "bots": 2})
    assert r.status_code == 201, r.text
    again = _bots(r.json())
    assert len(again) == 3 and first[0]["name"] in {b["name"] for b in again}
    assert len({b["name"] for b in again}) == 3


def test_a_room_left_to_bots_goes(register, db):
    a, b = register("Ana"), register("Bea")
    gid = _room(a)
    a.post(f"{API}/games/{gid}/bots")
    b.post(f"{API}/games/{gid}/join", json={})
    # the creator leaves: the room goes to the other person, never to a bot
    assert a.post(f"{API}/games/{gid}/leave").status_code == 204
    me = b.get(f"{API}/games/{gid}").json()
    assert next(p for p in me["participants"] if p["is_me"])["is_creator"]
    # the last person leaves: bots do not wait on their own
    assert b.post(f"{API}/games/{gid}/leave").status_code == 204
    assert db.scalar(select(Game).where(Game.public_id == gid)) is None


def _worker_round(db, dice):
    """What the worker does for bots each round: turns that are due, then auctions."""
    db.expire_all()
    run_timeouts(db, dice, now=utcnow() + timedelta(seconds=1))
    bots.bid_open_auctions(db, dice)


def test_people_and_bots_play_and_the_worker_moves_the_bots(register, dice, db):
    a, b = register("Ana"), register("Bea")
    gid = _room(a)
    b.post(f"{API}/games/{gid}/join", json={})
    a.post(f"{API}/games/{gid}/bots")
    a.post(f"{API}/games/{gid}/bots")
    game = a.post(f"{API}/games/{gid}/start").json()  # ScriptedDice keeps the order: Ana, Bea, bot, bot
    by_name = {p["name"]: p for p in game["participants"]}
    bot_ids = {p["id"] for p in game["participants"] if p["is_bot"]}
    bot_engine = {p["engine_id"] for p in game["participants"] if p["is_bot"]}

    def play_people_turn(client, version):
        g = client.post(f"{API}/games/{gid}/actions", json={"type": "roll", "version": version}).json()["game"]
        if "decline" in g["allowed_actions"]:
            g = client.post(f"{API}/games/{gid}/actions", json={"type": "decline", "version": g["version"]}).json()["game"]
        if "end_turn" in g["allowed_actions"]:
            g = client.post(f"{API}/games/{gid}/actions", json={"type": "end_turn", "version": g["version"]}).json()["game"]
        return g

    for _round in range(3):
        g = a.get(f"{API}/games/{gid}").json()
        assert g["my_turn"], g["current_participant_id"]
        g = play_people_turn(a, g["version"])
        g = play_people_turn(b, b.get(f"{API}/games/{gid}").json()["version"])
        # the bots' turns are due at once: a worker round each
        current = b.get(f"{API}/games/{gid}").json()["current_participant_id"]
        assert current in bot_ids
        row = db.scalar(select(Game).where(Game.public_id == gid))
        db.refresh(row)
        assert row.turn_deadline <= utcnow() + timedelta(seconds=1) and row.reminder_at is None
        for _ in range(2):
            _worker_round(db, dice)
        # people answer the open auctions (the bots already did) so that they close
        for client in (a, b):
            for auction in client.get(f"{API}/games/{gid}").json()["auctions"]:
                if auction["my_bid"] is None:
                    client.post(f"{API}/games/{gid}/auctions/{auction['key']}/bid", json={"amount": None})

    events = a.get(f"{API}/games/{gid}/events", params={"limit": 500}).json()
    by_bots = [e for e in events if e["player"] in bot_engine]
    kinds = {e["kind"] for e in by_bots}
    assert {"dice_rolled", "turn_started"} <= kinds
    assert "turn_timed_out" not in kinds and not any(e["auto"] for e in by_bots)  # they play, not the clock
    # the bots bought or bid along the way: (1, 2) lands on cheap streets
    assert "bought" in kinds or db.scalar(select(AuctionBid).where(AuctionBid.participant_id.in_(bot_ids)))

    # never a notice for a bot; people get theirs
    notes = db.scalars(select(Notification)).all()
    assert notes and all(n.user_id is not None for n in notes)
    assert not db.scalar(select(GameParticipant).where(GameParticipant.is_bot.is_(True),
                                                       GameParticipant.user_id.is_not(None)))
    # serialized like anyone else, with their mark
    g = b.get(f"{API}/games/{gid}").json()
    for p in g["participants"]:
        assert p["is_bot"] == (p["id"] in bot_ids)
    assert by_name["Ana"]["is_bot"] is False
    listed = b.get(f"{API}/games").json()[0]
    assert set(listed["players"]) == {p["name"] for p in g["participants"]}
    # nowhere among people: only Ana is suggested as a friend, and stats count people's own seats
    assert [s["name"] for s in b.get(f"{API}/friends").json()["suggestions"]] == ["Ana"]
    assert b.get(f"{API}/me/stats").json()["games"]["played"] == 1


def test_auctions_close_once_everyone_and_the_bots_answered(register, dice, db):
    a = register("Ana")
    gid = _room(a)
    a.post(f"{API}/games/{gid}/bots")
    game = a.post(f"{API}/games/{gid}/start").json()
    dice.queue = [(1, 2)]  # Ana lands on s02 and declines: an auction opens
    g = a.post(f"{API}/games/{gid}/actions", json={"type": "roll", "version": game["version"]}).json()["game"]
    g = a.post(f"{API}/games/{gid}/actions", json={"type": "decline", "version": g["version"]}).json()["game"]
    (auction,) = g["auctions"]
    bots.bid_open_auctions(db, dice)
    db.expire_all()
    g = a.get(f"{API}/games/{gid}").json()
    bot = _bots(g)[0]
    assert g["auctions"][0]["responded"] == [bot["id"]]
    # Ana's answer is the last one: it closes at once, and the bot's sealed bid wins over 30
    g = a.post(f"{API}/games/{gid}/auctions/{auction['key']}/bid", json={"amount": 30}).json()
    assert g["auctions"] == []
    row = db.scalar(select(AuctionRow))
    db.refresh(row)
    assert row.status == "resolved" and row.winner_participant_id == bot["id"] and 30 < row.price < 80


def test_bots_and_someone_on_autopilot_do_not_hold_an_auction(register, dice, db):
    """#365: with only bots left to answer, theirs is the last answer."""
    a = register("Ana")
    gid = _room(a)
    a.post(f"{API}/games/{gid}/bots")
    game = a.post(f"{API}/games/{gid}/start").json()
    dice.queue = [(1, 2)]
    g = a.post(f"{API}/games/{gid}/actions", json={"type": "roll", "version": game["version"]}).json()["game"]
    a.post(f"{API}/games/{gid}/actions", json={"type": "decline", "version": g["version"]})
    a.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    bots.bid_open_auctions(db, dice)
    db.expire_all()
    row = db.scalar(select(AuctionRow))
    assert row.status == "resolved" and row.winner_participant_id == _bots(a.get(f"{API}/games/{gid}").json())[0]["id"]


def _give(db, gid, owners, cash=None):
    """Hand squares out: {square: engine id}."""
    db.expire_all()
    game = db.scalar(select(Game).where(Game.public_id == gid))
    state = game_state(game)
    for square, owner in owners.items():
        state.properties[square].owner = owner
    for player, amount in (cash or {}).items():
        state.player(player).cash = amount
    game.state = state.model_dump(mode="json")
    db.commit()
    return state


def _streets(game, n):
    board = game["board"]
    return [s["id"] for s in board["squares"] if s.get("group") == board["groups"][n]["id"]]


def _table(register, bots_wanted=1):
    a = register("Ana")
    gid = _room(a)
    for _ in range(bots_wanted):
        a.post(f"{API}/games/{gid}/bots")
    game = a.post(f"{API}/games/{gid}/start").json()  # ScriptedDice keeps the order: Ana first
    me = next(p for p in game["participants"] if p["is_me"])
    return a, gid, game, me, _bots(game)


def _trade(client, gid, to, give=None, receive=None, **more):
    r = client.post(f"{API}/games/{gid}/trades", json={"to": to["id"], "give": give or {}, "receive": receive or {}, **more})
    assert r.status_code == 201, r.text
    return r.json()


def test_a_bot_answers_a_trade_at_once(register, dice, db):
    a, gid, game, me, (bot,) = _table(register)
    first, second = _streets(game, 2)[:2]
    _give(db, gid, {first: me["engine_id"], second: bot["engine_id"]})
    price = {s["id"]: s.get("price") for s in game["board"]["squares"]}

    no = _trade(a, gid, bot, {"cash": 10}, {"cash": 10})  # nothing in it for the bot
    assert (no["status"], no["reason"]) == ("rejected", "bot")

    yes = _trade(a, gid, bot, {"squares": [first]}, {"cash": 20})
    assert yes["status"] == "accepted"
    g = a.get(f"{API}/games/{gid}").json()
    assert g["state"]["properties"][first]["owner"] == bot["engine_id"]
    assert next(p for p in g["state"]["players"] if p["id"] == me["engine_id"])["cash"] == 1520

    # too little for its street: the same trade for more than the price, waiting for Ana
    low = _trade(a, gid, bot, {"cash": 10}, {"squares": [second]})
    assert low["status"] == "countered"
    (counter,) = [o for o in a.get(f"{API}/games/{gid}/trades").json() if o["status"] == "pending"]
    assert counter["incoming"] and counter["from"] == bot["id"]
    assert counter["give"]["squares"] == [second] and counter["receive"]["cash"] > price[second]
    r = a.post(f"{API}/trades/{counter['id']}/accept")
    assert r.status_code == 200, r.text
    assert r.json()["game"]["state"]["properties"][second]["owner"] == me["engine_id"]
    # nothing to tell anyone: Ana is there, and bots get no notices
    assert not db.scalar(select(Notification).where(Notification.kind.in_(("trade_offer", "trade_result"))))


def test_a_fair_deal_is_suggested_for_a_square(register, db):
    a, gid, game, me, (bot,) = _table(register)
    *owned, lacking = _streets(game, 2)
    _give(db, gid, dict.fromkeys(owned, me["engine_id"]) | {lacking: bot["engine_id"]})
    url = f"{API}/games/{gid}/trades/suggestion"
    offer = a.get(url, params={"square": lacking}).json()["offer"]
    assert offer["to"] == bot["id"] and offer["receive"]["squares"] == [lacking] and offer["give"]["cash"] > 0
    assert a.get(f"{API}/games/{gid}/trades").json() == []  # a draft: nothing saved or sent
    assert a.get(url, params={"square": owned[0]}).json() == {"offer": None}
    assert a.get(url, params={"square": "nowhere"}).json() == {"offer": None}
    assert register("Xenia").get(url, params={"square": lacking}).status_code == 404  # she does not play
    # sent as it comes, the bot takes it
    assert _trade(a, gid, bot, offer["give"], offer["receive"])["status"] == "accepted"
    assert a.get(f"{API}/games/{gid}").json()["state"]["properties"][lacking]["owner"] == me["engine_id"]


def _bot_turn(client, gid, dice, db):
    """Ana's turn, then the bot's, both to the tax square; the worker plays the second one."""
    dice.queue = [(1, 3), (1, 3)]
    g = client.get(f"{API}/games/{gid}").json()
    for step in ("roll", "end_turn"):
        g = client.post(f"{API}/games/{gid}/actions", json={"type": step, "version": g["version"]}).json()["game"]
    _worker_round(db, dice)
    db.expire_all()
    return client.get(f"{API}/games/{gid}").json()


def _incoming(client, gid):
    return [o for o in client.get(f"{API}/games/{gid}/trades").json() if o["incoming"]]


def test_a_bot_proposes_the_street_it_lacks_and_does_not_insist(register, dice, db):
    a, gid, game, me, (bot,) = _table(register)
    *owned, lacking = _streets(game, 2)
    _give(db, gid, dict.fromkeys(owned, bot["engine_id"]) | {lacking: me["engine_id"]})
    _bot_turn(a, gid, dice, db)
    (offer,) = _incoming(a, gid)
    assert offer["status"] == "pending" and offer["receive"]["squares"] == [lacking]
    assert offer["give"]["cash"] or offer["give"]["squares"]
    note = db.scalar(select(Notification).where(Notification.kind == "trade_offer"))
    assert note is not None and note.payload["from_name"] == bot["name"]

    assert a.post(f"{API}/trades/{offer['id']}/reject").status_code == 200
    db.expire_all()
    game_row = db.scalar(select(Game).where(Game.public_id == gid))
    seat = next(p for p in game_row.participants if p.is_bot)
    second = trades.bot_offers(db, game_row, seat)
    db.commit()
    assert second is not None and trades.bot_offers(db, game_row, seat) is None  # one open offer at a time
    db.commit()
    assert a.post(f"{API}/trades/{second.public_id}/reject").status_code == 200
    db.expire_all()
    assert trades.bot_offers(db, game_row, seat) is None  # asked twice: enough


def test_a_bot_takes_back_an_offer_that_no_longer_suits_it(register, dice, db):
    a, gid, game, me, (bot,) = _table(register)
    *owned, lacking = _streets(game, 2)
    _give(db, gid, dict.fromkeys(owned, bot["engine_id"]) | {lacking: me["engine_id"]})
    _bot_turn(a, gid, dice, db)
    _give(db, gid, {lacking: None})  # Ana no longer has it
    game_row = db.scalar(select(Game).where(Game.public_id == gid))
    assert trades.bot_offers(db, game_row, next(p for p in game_row.participants if p.is_bot)) is None
    db.commit()
    assert [o["status"] for o in _incoming(a, gid)] == ["cancelled"]


def test_bots_trade_among_themselves_in_their_turn(register, dice, db):
    a, gid, game, _, (one, two) = _table(register, bots_wanted=2)
    x, y = _streets(game, 2), _streets(game, 3)
    # each one has the street the other lacks
    _give(db, gid, dict.fromkeys([*x[:-1], y[-1]], one["engine_id"]) | dict.fromkeys([*y[:-1], x[-1]], two["engine_id"]))
    g = _bot_turn(a, gid, dice, db)
    assert any(len({g["state"]["properties"][s]["owner"] for s in group}) == 1 for group in (x, y))
    events = a.get(f"{API}/games/{gid}/events", params={"limit": 500}).json()
    assert 1 <= [e["kind"] for e in events].count("trade_executed") <= bots.MAX_DEALS
    assert a.get(f"{API}/games/{gid}/trades").json() == []  # not Ana's business beyond the history


def test_bots_alone_end_the_game(register, dice, db):
    a = register("Ana")
    gid = _room(a)
    a.post(f"{API}/games/{gid}/bots")
    a.post(f"{API}/games/{gid}/bots")
    game = a.post(f"{API}/games/{gid}/start").json()
    a.post(f"{API}/games/{gid}/actions", json={"type": "resign", "version": game["version"]})
    _worker_round(db, dice)
    g = a.get(f"{API}/games/{gid}").json()
    assert g["status"] == "finished"
    assert g["winner_participant_id"] in {p["id"] for p in _bots(g)}
    # and it says why: nobody from the administration ended it
    assert g["standings"]["reason"] == "only_bots"
    ended = db.scalar(select(GameEvent).where(GameEvent.kind == "game_finished"))
    assert ended.payload["reason"] == "only_bots"
    # games that ended like this up to v3.4.0 were saved as the administration's: they say it too
    ended.payload = {**ended.payload, "reason": "ended_by_admin"}
    db.commit()
    assert a.get(f"{API}/games/{gid}").json()["standings"]["reason"] == "only_bots"
    # the person is told how it ended; the bots are not
    notes = db.scalars(select(Notification).where(Notification.kind == "game_finished")).all()
    assert len(notes) == 1


def test_a_rematch_brings_the_bots_back(register, dice, db):
    a, b = register("Ana"), register("Bea")
    gid = _room(a)
    b.post(f"{API}/games/{gid}/join", json={})
    bot = _bots(a.post(f"{API}/games/{gid}/bots").json())[0]
    a.post(f"{API}/games/{gid}/start")
    db.execute(update(Game).where(Game.public_id == gid).values(status="finished"))
    db.commit()
    again = b.post(f"{API}/games/{gid}/rematch").json()
    (back,) = _bots(again)
    assert (back["name"], back["piece"]) == (bot["name"], bot["piece"])
    assert len(again["participants"]) == 3
    # and its new creator can take it out
    assert b.post(f"{API}/games/{again['id']}/participants/{back['id']}/remove").status_code == 204


def test_a_rematch_brings_only_the_bots_picked(register, dice, db):
    a = register("Ana")
    gid = _room(a)
    a.post(f"{API}/games/{gid}/bots")
    stays, goes = _bots(a.post(f"{API}/games/{gid}/bots").json())
    a.post(f"{API}/games/{gid}/start")
    db.execute(update(Game).where(Game.public_id == gid).values(status="finished"))
    db.commit()
    old = a.get(f"{API}/games/{gid}").json()
    assert not any(p["gone"] for p in old["participants"])  # a bot has no account, but it can come back
    again = a.post(f"{API}/games/{gid}/rematch", json={"name": "Otra", "invite": [stays["id"]]}).json()
    assert [p["name"] for p in _bots(again)] == [stays["name"]] and goes["name"] != stays["name"]
