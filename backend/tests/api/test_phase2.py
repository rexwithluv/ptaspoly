from datetime import timedelta

from sqlalchemy import select, update

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import AuctionRow, Game, GameParticipant, Notification, TradeOfferRow, User
from ptaspoly_api.notifications.dispatcher import Dispatcher, enqueue
from ptaspoly_api.services.auctions import resolve_answered, resolve_due
from ptaspoly_api.services.trades import expire_offers

from .conftest import API, FakeNotifier, ScriptedDice
from .test_games import act, setup_game


def ids(game):
    return {p["name"]: p for p in game["participants"]}


def give_square(db, gid, square, owner_name):
    game = db.scalar(select(Game).where(Game.public_id == gid))
    owner = next(p for p in game.participants if p.user.display_name == owner_name)
    state = dict(game.state)
    props = dict(state["properties"])
    props[square] = {**props[square], "owner": owner.engine_id}
    state["properties"] = props
    game.state = state
    db.commit()


# ------------------------------------------------------------------ auctions


def _decline_s03(dice, a, gid, game):
    dice.queue = [(2, 4)]
    g = act(a, gid, "roll", game["version"]).json()["game"]
    return act(a, gid, "decline", g["version"]).json()["game"]


def test_sealed_auction_closes_early_when_everyone_answered(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    g = _decline_s03(dice, a, gid, game)
    assert len(g["auctions"]) == 1
    key = g["auctions"][0]["key"]
    assert g["auctions"][0]["square"] == "s03"
    # opener is not notified, the others are
    told = select(User.display_name).join(Notification, Notification.user_id == User.id).where(Notification.kind == "auction_opened")
    assert sorted(db.scalars(told)) == sorted(set(ids(g)) - {"Ana"})
    r = b.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": 150})
    assert r.status_code == 200
    seen_by_c = c.get(f"{API}/games/{gid}/state").json()["auctions"][0]
    assert seen_by_c["my_bid"] is None and len(seen_by_c["responded"]) == 1  # amounts stay secret
    assert "amount" not in str(seen_by_c["responded"])
    assert c.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": 5}).json()["detail"]["code"] == "bid_too_low"
    assert c.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": 9999}).json()["detail"]["code"] == "bid_too_high"
    c.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": 120})
    g = a.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": None}).json()  # pass -> everyone answered
    assert g["auctions"] == []
    assert g["state"]["properties"]["s03"]["owner"] == ids(g)["Bea"]["engine_id"]
    events = a.get(f"{API}/games/{gid}/events").json()
    won = next(e for e in events if e["kind"] == "auction_won")
    assert won["data"]["price"] == 150 and len(won["data"]["bids"]) == 2
    db.rollback()  # fresh snapshot (REPEATABLE READ on MariaDB)
    assert db.scalar(select(Notification).where(Notification.kind == "auction_won"))


def test_auction_resolved_by_worker_at_deadline(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    g = _decline_s03(dice, a, gid, game)
    key = g["auctions"][0]["key"]
    c.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": 90})
    row = db.scalar(select(AuctionRow))
    row.ends_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert resolve_due(db, ScriptedDice()) == 1
    db.expire_all()
    g = a.get(f"{API}/games/{gid}").json()
    assert g["state"]["properties"]["s03"]["owner"] == ids(g)["Cris"]["engine_id"]
    assert db.scalar(select(AuctionRow)).status == "resolved"


def _bid(client, gid, key, amount):
    r = client.post(f"{API}/games/{gid}/auctions/{key}/bid", json={"amount": amount})
    assert r.status_code == 200, r.text
    return r.json()


def test_an_auction_does_not_wait_for_who_is_on_autopilot(register, dice, db):
    """#365: nobody answers for them, so it used to stay open until its deadline."""
    gid, (a, b, c), game = setup_game(register)
    c.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    g = _decline_s03(dice, a, gid, game)
    (auction,) = g["auctions"]
    assert auction["total"] == 2 and auction["responded"] == []
    assert resolve_answered(db, dice) == 0  # Ana and Bea are still awaited
    g = _bid(b, gid, auction["key"], 70)
    assert len(g["auctions"]) == 1 and g["auctions"][0]["total"] == 2
    g = _bid(a, gid, auction["key"], None)
    assert g["auctions"] == []
    assert g["state"]["properties"]["s03"]["owner"] == ids(g)["Bea"]["engine_id"]


def test_who_is_on_autopilot_can_still_bid(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    c.post(f"{API}/games/{gid}/autopilot", json={"on": True})
    g = _decline_s03(dice, a, gid, game)
    key = g["auctions"][0]["key"]
    g = _bid(c, gid, key, 90)
    assert len(g["auctions"]) == 1 and g["auctions"][0]["total"] == 3  # hers counts too
    _bid(a, gid, key, 80)
    g = _bid(b, gid, key, None)
    assert g["state"]["properties"]["s03"]["owner"] == ids(g)["Cris"]["engine_id"]


def test_an_auction_closes_when_the_last_one_missing_stops_playing(register, dice, db):
    """On autopilot by hand or by a timeout, on holiday or out of the game: the worker closes it."""
    gid, (a, b, c), game = setup_game(register)
    g = _decline_s03(dice, a, gid, game)
    key = g["auctions"][0]["key"]
    _bid(a, gid, key, None)
    _bid(b, gid, key, 70)
    assert resolve_answered(db, dice) == 0
    c.patch(f"{API}/me", json={"away_until": (utcnow() + timedelta(days=3)).isoformat()})
    assert resolve_answered(db, dice) == 1
    assert resolve_answered(db, dice) == 0
    g = a.get(f"{API}/games/{gid}").json()
    assert g["auctions"] == [] and g["state"]["properties"]["s03"]["owner"] == ids(g)["Bea"]["engine_id"]


def test_back_from_autopilot_or_holiday_the_auction_waits_again(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    c.patch(f"{API}/me", json={"away_until": (utcnow() + timedelta(days=3)).isoformat()})
    g = _decline_s03(dice, a, gid, game)
    assert g["auctions"][0]["total"] == 2
    c.patch(f"{API}/me", json={"away_until": None})
    key = g["auctions"][0]["key"]
    _bid(a, gid, key, None)
    g = _bid(b, gid, key, 70)
    assert g["auctions"][0]["total"] == 3 and resolve_answered(db, dice) == 0


def test_with_everyone_on_autopilot_the_street_stays_free(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    _decline_s03(dice, a, gid, game)
    db.execute(update(GameParticipant).values(autopilot=True))
    db.commit()
    assert resolve_answered(db, dice) == 1
    g = a.get(f"{API}/games/{gid}").json()
    assert g["auctions"] == [] and g["state"]["properties"]["s03"]["owner"] is None


def test_bidding_does_not_change_the_engine_version(register, dice):
    gid, (a, b, c), game = setup_game(register)
    g = _decline_s03(dice, a, gid, game)
    before = g["version"]
    b.post(f"{API}/games/{gid}/auctions/{g['auctions'][0]['key']}/bid", json={"amount": 100})
    # the active player can keep playing with the version she had: no 409
    assert act(a, gid, "end_turn", before).status_code == 200


# ------------------------------------------------------------------ trades


def test_trade_offer_accept_flow(register, db):
    gid, (a, b, c), game = setup_game(register)
    give_square(db, gid, "s01", "Ana")
    give_square(db, gid, "s05", "Bea")
    p = ids(game)
    r = a.post(f"{API}/games/{gid}/trades", json={
        "to": p["Bea"]["id"], "give": {"squares": ["s01"], "cash": 50}, "receive": {"squares": ["s05"]},
        "note": "¿Te animas?"})
    assert r.status_code == 201, r.text
    offer = r.json()
    assert not offer["incoming"]
    assert db.scalar(select(Notification).where(Notification.kind == "trade_offer"))
    inbox = b.get(f"{API}/games/{gid}/trades").json()
    assert inbox[0]["incoming"] and inbox[0]["note"] == "¿Te animas?"
    assert c.get(f"{API}/games/{gid}/trades").json() == []  # private to the two players
    assert b.get(f"{API}/games/{gid}").json()["trades_pending"]["incoming"] == 1
    r = b.post(f"{API}/trades/{offer['id']}/accept")
    assert r.status_code == 200, r.text
    g = r.json()["game"]
    assert g["state"]["properties"]["s01"]["owner"] == p["Bea"]["engine_id"]
    assert g["state"]["properties"]["s05"]["owner"] == p["Ana"]["engine_id"]
    events = c.get(f"{API}/games/{gid}/events").json()
    assert any(e["kind"] == "trade_executed" for e in events)  # visible to everyone once done
    db.rollback()
    assert db.scalar(select(Notification).where(Notification.kind == "trade_result"))


def test_invalid_trade_rejected_at_creation_and_at_acceptance(register, db):
    gid, (a, b, c), game = setup_game(register)
    p = ids(game)
    r = a.post(f"{API}/games/{gid}/trades", json={"to": p["Bea"]["id"], "give": {"squares": ["s01"]}, "receive": {"cash": 1}})
    assert r.json()["detail"]["code"] == "trade_not_owner"
    give_square(db, gid, "s01", "Ana")
    offer = a.post(f"{API}/games/{gid}/trades", json={"to": p["Bea"]["id"], "give": {"squares": ["s01"]}, "receive": {"cash": 1}}).json()
    give_square(db, gid, "s01", "Cris")  # Ana no longer owns it
    r = b.post(f"{API}/trades/{offer['id']}/accept")
    assert r.status_code == 422
    db.expire_all()
    assert db.scalar(select(TradeOfferRow)).status == "invalid"


def test_reject_cancel_counter_and_expire(register, db):
    gid, (a, b, c), game = setup_game(register)
    p = ids(game)
    o1 = a.post(f"{API}/games/{gid}/trades", json={"to": p["Bea"]["id"], "give": {"cash": 10}, "receive": {"cash": 1}}).json()
    assert c.post(f"{API}/trades/{o1['id']}/reject").status_code == 404  # not hers
    assert b.post(f"{API}/trades/{o1['id']}/reject").json()["status"] == "rejected"
    o2 = a.post(f"{API}/games/{gid}/trades", json={"to": p["Bea"]["id"], "give": {"cash": 20}, "receive": {"cash": 1}}).json()
    counter = b.post(f"{API}/games/{gid}/trades", json={
        "to": p["Ana"]["id"], "give": {"cash": 1}, "receive": {"cash": 40}, "counter_of": o2["id"]})
    assert counter.status_code == 201
    statuses = {o["id"]: o["status"] for o in a.get(f"{API}/games/{gid}/trades").json()}
    assert statuses[o2["id"]] == "countered"
    assert b.post(f"{API}/trades/{counter.json()['id']}/cancel").json()["status"] == "cancelled"
    o3 = a.post(f"{API}/games/{gid}/trades", json={"to": p["Bea"]["id"], "give": {"cash": 5}, "receive": {"cash": 1}}).json()
    row = db.scalar(select(TradeOfferRow).where(TradeOfferRow.public_id == o3["id"]))
    row.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert expire_offers(db) == 1


def test_a_counter_offer_answers_whoever_made_the_offer_and_changes_something(register, db):
    gid, (a, b, c), game = setup_game(register)
    p = ids(game)
    for square, owner in (("s01", "Ana"), ("s02", "Bea"), ("s03", "Bea")):
        give_square(db, gid, square, owner)
    trades = f"{API}/games/{gid}/trades"
    offer = a.post(trades, json={"to": p["Bea"]["id"], "give": {"squares": ["s01"], "cash": 200}, "receive": {"squares": ["s02", "s03"]}}).json()
    assert offer["answers"] is None
    mirror = {"to": p["Ana"]["id"], "give": {"squares": ["s03", "s02"]}, "receive": {"squares": ["s01"], "cash": 200}, "counter_of": offer["id"]}

    def refused(who, body):
        r = who.post(trades, json=body)
        return r.status_code, r.json()["detail"]["code"]

    assert refused(b, mirror) == (422, "counter_same")  # the same trade, in another order
    assert refused(b, {**mirror, "note": "por favor"}) == (422, "counter_same")
    assert refused(b, {**mirror, "to": p["Cris"]["id"], "receive": {"cash": 5}}) == (422, "counter_other")
    assert refused(c, {**mirror, "give": {"cash": 1}, "receive": {"cash": 5}}) == (404, "offer_not_found")  # not theirs to answer
    db.expire_all()
    assert [o.status for o in db.scalars(select(TradeOfferRow))] == ["pending"]  # and the offer is still there

    counter = b.post(trades, json={**mirror, "give": {"squares": ["s03"]}, "receive": {"squares": ["s01"], "cash": 150}})
    assert counter.status_code == 201
    answers = {"give": {"cash": 0, "squares": ["s02", "s03"], "jail_cards": 0}, "receive": {"cash": 200, "squares": ["s01"], "jail_cards": 0}}
    assert counter.json()["answers"] == answers
    seen = {o["id"]: o for o in a.get(trades).json()}
    assert seen[counter.json()["id"]]["answers"] == answers and seen[offer["id"]]["status"] == "countered"
    assert c.get(trades).json() == []
    assert refused(b, {**mirror, "give": {"squares": ["s02"]}}) == (409, "offer_closed")  # answered already

    db.commit()
    note = db.scalars(select(Notification).where(Notification.kind == "trade_offer").order_by(Notification.id.desc())).first()
    message = Dispatcher(notifiers={}).build_message(note, db.get(User, note.user_id))
    assert message.title == "Contraoferta" and "Bea te hace una contraoferta" in message.body


# ------------------------------------------------------------------ debts, off-turn, seen


def test_manual_debt_gets_short_deadline(register, dice, db):
    gid, (a, b, c), game = setup_game(register)
    for sq in ("s03", "s04", "s05"):
        give_square(db, gid, sq, "Bea")
    give_square(db, gid, "s21", "Ana")
    g = db.scalar(select(Game).where(Game.public_id == gid))
    state = dict(g.state)
    state["properties"] = {**state["properties"], "s03": {**state["properties"]["s03"], "level": 5}}
    players = [dict(x) for x in state["players"]]
    ana = next(x for x in players if x["id"] == next(p for p in g.participants if p.user.display_name == "Ana").engine_id)
    ana["cash"] = 400
    state["players"] = players
    g.state = state
    db.commit()
    dice.queue = [(2, 4)]
    r = act(a, gid, "roll", a.get(f"{API}/games/{gid}/state").json()["version"]).json()["game"]
    assert r["state"]["phase"] == "raising_funds" and r["state"]["debt"]["amount"] == 510
    assert "mortgage" in r["square_actions"]["s21"]
    deadline = r["turn_deadline"]
    from datetime import datetime
    assert datetime.fromisoformat(deadline) <= utcnow() + timedelta(minutes=121)
    g2 = act(a, gid, "mortgage", r["version"], square="s21").json()["game"]
    g3 = act(a, gid, "pay_debt", g2["version"]).json()["game"]
    assert g3["state"]["phase"] == "manage"


def test_off_turn_management_and_square_actions(register, db):
    gid, (a, b, c), game = setup_game(register)
    give_square(db, gid, "s09", "Cris")
    g = c.get(f"{API}/games/{gid}").json()
    assert g["square_actions"]["s09"] == ["mortgage"]
    r = act(c, gid, "mortgage", g["version"], square="s09")
    assert r.status_code == 200
    assert r.json()["game"]["state"]["properties"]["s09"]["mortgaged"]


def test_build_a_whole_group_with_one_action(register, db):
    gid, (a, b, c), game = setup_game(register)
    for sid in ("s03", "s04", "s05"):
        give_square(db, gid, sid, "Ana")
    g = a.get(f"{API}/games/{gid}").json()
    step = g["group_builds"]["g2"]
    assert step == {"squares": ["s03", "s04", "s05"], "level": 1, "cost": 150, "missing": 0, "blocked": None}
    assert b.get(f"{API}/games/{gid}").json()["group_builds"] == {}  # what you can do is only yours
    r = act(a, gid, "build_group", g["version"], square="s03")
    assert r.status_code == 200
    assert [e["kind"] for e in r.json()["events"]] == ["group_built"]
    assert [r.json()["game"]["state"]["properties"][s]["level"] for s in step["squares"]] == [1, 1, 1]


def test_unread_and_seen(register, dice):
    gid, (a, b, c), game = setup_game(register)
    dice.queue = [(2, 4)]
    g = act(a, gid, "roll", game["version"]).json()["game"]
    act(a, gid, "buy", g["version"])
    listing = b.get(f"{API}/games").json()
    assert listing[0]["unread"] > 0
    latest = b.get(f"{API}/games/{gid}").json()["latest_seq"]
    assert b.post(f"{API}/games/{gid}/seen", json={"seq": latest}).status_code == 204
    assert b.get(f"{API}/games").json()[0]["unread"] == 0


def test_rematch_creates_lobby_with_same_players(register, db):
    gid, (a, b, c), g = setup_game(register)
    act(b, gid, "resign", g["version"])
    g = a.get(f"{API}/games/{gid}/state").json()
    act(c, gid, "resign", g["version"])
    r = a.post(f"{API}/games/{gid}/rematch")
    assert r.status_code == 201, r.text
    new = r.json()
    assert new["status"] == "lobby" and len(new["participants"]) == 3 and "(revancha)" in new["name"]
    assert db.scalar(select(Notification).where(Notification.kind == "game_invite"))


def test_rematch_on_a_board_that_is_gone(register, db):
    """Tui was retired and its file removed: a rematch of a game on it is played on the default board."""
    gid, (a, b, c), g = setup_game(register)
    db.scalar(select(Game).where(Game.public_id == gid)).board_id = "tui"
    db.commit()
    act(b, gid, "resign", g["version"])
    g = a.get(f"{API}/games/{gid}/state").json()
    act(c, gid, "resign", g["version"])
    r = a.post(f"{API}/games/{gid}/rematch")
    assert r.status_code == 201, r.text
    assert r.json()["board_id"] == "default" and r.json()["board"]["id"] == "default"


def _finished(register, settings=None):
    gid, (a, b, c), g = setup_game(register, settings)
    act(b, gid, "resign", g["version"])
    g = a.get(f"{API}/games/{gid}/state").json()
    act(c, gid, "resign", g["version"])
    return gid, (a, b, c), a.get(f"{API}/games/{gid}").json()


def test_rematch_as_chosen(register, db):
    """«Revancha» in Nueva partida: another name, other rules, and only the players kept ticked."""
    gid, (a, b, c), old = _finished(register, {"rules": {"salary": 300}})
    bea = next(p for p in old["participants"] if p["name"] == "Bea")
    cris = next(p for p in old["participants"] if p["name"] == "Cris")
    assert not bea["gone"]
    settings = {**old["settings"], "turn_timeout_minutes": 60,
                "rules": {**old["settings"]["rules"], "streetlights": True, "max_rounds": 20}}
    r = a.post(f"{API}/games/{gid}/rematch", json={
        "name": "  Otra más  ", "board_id": "default", "settings": settings, "public": True, "invite": [bea["id"]]})
    assert r.status_code == 201, r.text
    new = r.json()
    assert new["name"] == "Otra más" and new["public"] and new["status"] == "lobby"
    assert new["settings"]["turn_timeout_minutes"] == 60
    rules = new["settings"]["rules"]
    assert rules["streetlights"] and rules["max_rounds"] == 20 and rules["salary"] == 300
    # Bea comes with her piece of before; Cris was unticked: not seated, no notice
    seated = {p["name"]: p["piece"] for p in new["participants"]}
    assert seated == {"Ana": next(p["piece"] for p in old["participants"] if p["is_me"]), "Bea": "empanada"}
    invites = db.scalars(select(Notification).where(Notification.kind == "game_invite")).all()
    assert len(invites) == 1 and db.get(User, invites[0].user_id).display_name == "Bea"
    # nobody else can be slipped in: ids that did not play the old game are ignored
    r = a.post(f"{API}/games/{gid}/rematch", json={"name": "Sola", "invite": [cris["id"] + 999, old["participants"][0]["id"]]})
    assert r.status_code == 201 and [p["name"] for p in r.json()["participants"]] == ["Ana"]


def test_rematch_with_a_body_is_validated_like_a_new_game(register):
    gid, (a, _b, _c), old = _finished(register)
    assert a.post(f"{API}/games/{gid}/rematch", json={"name": ""}).status_code == 422
    assert a.post(f"{API}/games/{gid}/rematch", json={"name": "X", "board_id": "nope"}).json()["detail"]["code"] == "unknown_board"
    bad = {**old["settings"], "turn_timeout_minutes": 1}
    assert a.post(f"{API}/games/{gid}/rematch", json={"name": "X", "settings": bad}).status_code == 422


def test_rematch_rules_the_old_game_did_not_have(register, db):
    """A game from before «automático al vencer» is rematched with it on, like any new game."""
    gid, (a, _b, _c), old = _finished(register)
    game = db.scalar(select(Game).where(Game.public_id == gid))
    game.settings = {k: v for k, v in game.settings.items() if k != "autopilot_after_timeout"}
    db.commit()
    stored = a.get(f"{API}/games/{gid}").json()["settings"]
    assert "autopilot_after_timeout" not in stored
    new = a.post(f"{API}/games/{gid}/rematch", json={"name": "Nueva", "settings": stored}).json()
    assert new["settings"]["autopilot_after_timeout"] is True
    # an old game that had it off keeps it off: that was its choice
    game.settings = {**game.settings, "autopilot_after_timeout": False}
    db.commit()
    again = a.post(f"{API}/games/{gid}/rematch", json={"name": "Nueva", "settings": game.settings}).json()
    assert again["settings"]["autopilot_after_timeout"] is False


def test_a_friend_carries_their_id_while_the_game_goes_on(register):
    """Their name opens their profile from the game; nobody else's id is shown."""
    a, b, c = register("Ana"), register("Bea"), register("Cris")
    fid = a.post(f"{API}/friends/requests", json={"nick": b.get(f"{API}/me").json()["username"]}).json()["friendship_id"]
    assert b.post(f"{API}/friends/requests/{fid}/accept").status_code == 200
    gid = a.post(f"{API}/games", json={"name": "Os xoves"}).json()["id"]
    for p in (b, c):
        p.post(f"{API}/games/{gid}/join", json={})
    a.post(f"{API}/games/{gid}/start")
    seen = {p["name"]: p.get("friend_id") for p in a.get(f"{API}/games/{gid}").json()["participants"]}
    assert seen == {"Ana": None, "Bea": b.get(f"{API}/me").json()["id"], "Cris": None}


def test_rematch_with_friends_who_did_not_play(register, db):
    """«Invitar» in a rematch: the players of before and, below, friends who were not in that game."""
    gid, (a, b, c), _old = _finished(register)
    iria = register("Iria")
    for friend in (iria, b):
        nick = friend.get(f"{API}/me").json()["username"]
        fid = a.post(f"{API}/friends/requests", json={"nick": nick}).json()["friendship_id"]
        assert friend.post(f"{API}/friends/requests/{fid}/accept").status_code == 200
    old = a.get(f"{API}/games/{gid}").json()
    by_name = {p["name"]: p for p in old["participants"]}
    # only the players who are already friends carry their id, and only for whoever played
    bea_id = b.get(f"{API}/me").json()["id"]
    assert by_name["Bea"]["friend_id"] == bea_id and "friend_id" not in by_name["Cris"]
    assert "friend_id" not in by_name["Ana"]
    # Cris has no friends there: nothing is marked for her
    assert all("friend_id" not in p for p in c.get(f"{API}/games/{gid}").json()["participants"])
    iria_id = iria.get(f"{API}/me").json()["id"]
    r = a.post(f"{API}/games/{gid}/rematch", json={
        "name": "Con Iria", "settings": old["settings"], "invite": [by_name["Bea"]["id"]], "friends": [iria_id, bea_id]})
    assert r.status_code == 201, r.text
    assert sorted(p["name"] for p in r.json()["participants"]) == ["Ana", "Bea", "Iria"]
    kinds = {db.get(User, n.user_id).display_name: n.kind for n in db.scalars(select(Notification).where(
        Notification.kind.in_(("game_invite", "friend_invite")))).all()}
    assert kinds == {"Bea": "game_invite", "Iria": "friend_invite"}


# ------------------------------------------------------------------ profile: UI, vacation, quiet hours


def test_ui_prefs_and_timezone(register):
    c = register("Ana")
    me = c.patch(f"{API}/me", json={"ui_prefs": {"theme": "tradicional", "view": "3d", "sound": True},
                                     "timezone": "Atlantic/Canary"}).json()
    assert me["ui_prefs"]["theme"] == "tradicional" and me["ui_prefs"]["view"] == "3d"
    assert me["timezone"] == "Atlantic/Canary"
    assert c.patch(f"{API}/me", json={"timezone": "Mars/Olympus"}).status_code == 400
    assert c.patch(f"{API}/me", json={"ui_prefs": {"theme": "neon"}}).status_code == 422


def test_ui_prefs_props_view(register):
    """#184: how to see your properties is a preference of each person; the list, as always, by default."""
    c = register("Ana")
    assert c.get(f"{API}/me").json()["ui_prefs"]["props_view"] == "list"
    for view in ("deeds", "cards", "table", "list"):
        assert c.patch(f"{API}/me", json={"ui_prefs": {"props_view": view}}).json()["ui_prefs"]["props_view"] == view
    assert c.patch(f"{API}/me", json={"ui_prefs": {"props_view": "carousel"}}).status_code == 422


def test_ui_prefs_festive(register):
    """The app dresses up on the holidays unless the person turns it off."""
    c = register("Ana")
    assert c.get(f"{API}/me").json()["ui_prefs"]["festive"] is True
    assert c.patch(f"{API}/me", json={"ui_prefs": {"festive": False}}).json()["ui_prefs"]["festive"] is False


def test_ui_prefs_keep_what_another_device_changed(register):
    """#324: each device sends only what was touched, and the rest stays as the account has it."""
    c = register("Ana")
    c.patch(f"{API}/me", json={"ui_prefs": {"theme": "rua", "dark": "dark"}})
    c.patch(f"{API}/me", json={"ui_prefs": {"sound": False}})
    prefs = c.get(f"{API}/me").json()["ui_prefs"]
    assert (prefs["theme"], prefs["dark"], prefs["sound"]) == ("rua", "dark", False)
    assert prefs["music_volume"] == 45  # never chosen: the default, today's and tomorrow's
    # an app from before, still open, sends them all: as always
    c.patch(f"{API}/me", json={"ui_prefs": {**prefs, "theme": "casina"}})
    prefs = c.get(f"{API}/me").json()["ui_prefs"]
    assert (prefs["theme"], prefs["dark"], prefs["sound"]) == ("casina", "dark", False)


def test_ui_prefs_background_music(register):
    c = register("Ana")
    # off by default, for accounts that never chose (stored preferences without these fields too)
    prefs = c.get(f"{API}/me").json()["ui_prefs"]
    assert prefs["music"] is False and prefs["music_volume"] == 45
    me = c.patch(f"{API}/me", json={"ui_prefs": {"sound": True, "music": True, "music_volume": 30}}).json()
    assert me["ui_prefs"]["music"] is True and me["ui_prefs"]["music_volume"] == 30
    assert c.get(f"{API}/me").json()["ui_prefs"]["music_volume"] == 30
    assert c.patch(f"{API}/me", json={"ui_prefs": {"music_volume": 101}}).status_code == 422
    assert c.patch(f"{API}/me", json={"ui_prefs": {"music_volume": -1}}).status_code == 422


def test_vacation_shortens_my_turn_and_mutes_notifications(register, db):
    gid, (a, b, c), game = setup_game(register)
    until = (utcnow() + timedelta(days=3)).isoformat()
    me = a.patch(f"{API}/me", json={"away_until": until}).json()
    assert me["away_until"]
    g = a.get(f"{API}/games/{gid}").json()
    from datetime import datetime
    assert datetime.fromisoformat(g["turn_deadline"]) <= utcnow() + timedelta(minutes=11)
    ana = db.scalar(select(User).where(User.display_name == "Ana"))
    enqueue(db, ana.id, "your_turn", {"game_name": "X", "game_public_id": gid}, "vac-1")
    db.commit()
    push = FakeNotifier("push")
    Dispatcher(notifiers={"push": push}).process_pending(db)
    note = db.scalar(select(Notification).where(Notification.dedup_key == "vac-1"))
    assert note.status == "skipped" and push.sent == []


def test_quiet_hours_postpone_game_notifications(register, db):
    c = register("Ana")
    c.patch(f"{API}/me", json={"quiet_start": 0, "quiet_end": 1439, "timezone": "UTC"})  # always quiet
    ana = db.scalar(select(User))
    enqueue(db, ana.id, "your_turn", {"game_name": "X", "game_public_id": "abc"}, "quiet-1")
    db.commit()
    Dispatcher(notifiers={"push": FakeNotifier("push")}).process_pending(db)
    note = db.scalar(select(Notification).where(Notification.dedup_key == "quiet-1"))
    assert note.status == "pending" and note.attempts == 0 and note.next_attempt_at > utcnow()


def test_help_rules(client):
    r = client.get(f"{API}/help/rules", params={"locale": "gl"})
    assert r.status_code == 200 and "Cruising" in r.json()["markdown"]
