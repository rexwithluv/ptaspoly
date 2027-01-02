"""Achievements (v3): each one with a game that gives it (and another that almost does), and the way
from the worker that reads the games to the prize on the profile."""

import random
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from ptaspoly_api.db import utcnow
from ptaspoly_api.models import Achievement, Game, GameEvent, GameFeats, GameParticipant, User
from ptaspoly_api.services import achievements as svc
from ptaspoly_api.services.feats import REV, Ev, fold, new_facts
from ptaspoly_engine import load_board

from ..engine.conftest import CONFIG_DIR
from .conftest import API, PASSWORD
from .test_friends import _befriend, _me
from .test_games import act, setup_game

BOARDS = {b: load_board(CONFIG_DIR, b).model_dump(mode="json") for b in ("default", "usc", "boyberry")}
NOON = datetime(2026, 5, 6, 10, 0)  # a Wednesday, midday in Madrid
SQ = {b: [s["id"] for s in snap["squares"]] for b, snap in BOARDS.items()}
STREETS = [s["id"] for s in BOARDS["default"]["squares"] if s["type"] == "street"]
TRANSIT = [s["id"] for s in BOARDS["default"]["squares"] if s["type"] == "transit"]
UTILITY = [s["id"] for s in BOARDS["default"]["squares"] if s["type"] == "utility"]
TAXES = [i for i, s in enumerate(BOARDS["default"]["squares"]) if s["type"] == "tax"]
BY_PRICE = sorted(STREETS, key=lambda s: next(q["price"] for q in BOARDS["default"]["squares"] if q["id"] == s))
GROUPS: dict[str, list[str]] = {}
for _s in BOARDS["default"]["squares"]:
    if _s["group"]:
        GROUPS.setdefault(_s["group"], []).append(_s["id"])
G1, G2 = list(GROUPS.values())[:2]


def ev(kind, player="a", at=NOON, auto=False, **data):
    return Ev(kind, {"player": player, **data}, auto, at)


def buy(*squares, player="a"):
    return [ev("bought", player, square=s, price=1) for s in squares]


def turn(player="a", at=NOON, wait=300, dice=(1, 2), auto=False):
    return [ev("turn_started", player, at, turn=1, round=1),
            ev("dice_rolled", player, at + timedelta(seconds=wait), auto, dice=list(dice), doubles=dice[0] == dice[1])]


def played(*events, board="default", won=True, players=("a", "b", "c"), bots=0, days=0.1, finished=True, reason="last_standing",
           worth=None, people=None, start=NOON, game_id=1):
    order = [ev("game_started", None, start, order=list(players))]
    end = [ev("game_finished", "a" if won else "b", reason=reason, net_worth={"a": 100} if worth is None else worth)] if finished else []
    facts = fold(new_facts({}), BOARDS[board], [*order, *events, *end], {"a": "Europe/Madrid"})
    ids = people or {p: i for i, p in enumerate(players, 1)}
    return svc.Played(game_id, facts["board"], facts["seats"]["a"], "a", facts, finished, won, start,
                      start + timedelta(days=days), ids, bots)


def value(key, *games, **extra):
    from zoneinfo import ZoneInfo

    t = svc.Totals(list(games), ZoneInfo("Europe/Madrid"), ["default", "usc"], **extra)
    d = svc.BY_KEY[key]
    best = svc._value(d, t)[0]
    return sum(1 for g in svc._goals(d, t) if d.reached(best, g))


def at(hour, minute=0, day=6, month=5, year=2026):
    """That time in Madrid, as the database keeps it."""
    from zoneinfo import ZoneInfo

    return datetime(year, month, day, hour, minute, tzinfo=ZoneInfo("Europe/Madrid")).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


def go(*path, first=0):
    """Moves square by square; crossing «Salida» when it starts again."""
    out, pos = [], first
    for to in path:
        out.append(ev("moved", **{"from": pos, "to": to, "steps": (to - pos) % 40 or 40}))
        pos = to
    return out


def church(square, player="a"):
    return [ev("built", player, square=square, level=lv, cost=1) for lv in range(1, 6)]


def won_auction(price, *others, player="a", min_bid=10):
    bids = [{"player": player, "amount": price}, *({"player": p, "amount": n} for p, n in others)]
    return [ev("auction_opened", None, auction="x", square=STREETS[0], min_bid=min_bid),
            ev("auction_won", player, auction="x", square=STREETS[0], price=price, bids=bids)]


def trade(give=(), get=(), give_cash=0, get_cash=0, to="b"):
    return ev("trade_executed", to=to, give_cash=give_cash, give_squares=list(give), give_jail_cards=0,
              receive_cash=get_cash, receive_squares=list(get), receive_jail_cards=0)


def rent(amount=20, payer="b", to="a"):
    return ev("paid", payer, amount=amount, to=to, reason="rent", square=STREETS[0])


ALL = [*STREETS, *TRANSIT, *UTILITY]
ONE_EACH = [g[0] for g in GROUPS.values()]
NIGHT = [at(3, 12, day=d) for d in range(1, 21)]
PRAYER = {"amount": 5, "to": "b", "reason": "rent"}

# achievement → (events that give its first level, events that fall short)
CASES = {
    "night_owl": (turn(at=at(2, 30)), [*turn(at=at(1, 30)), *turn(at=at(5, 1)), *turn(at=at(3), auto=True)]),
    "late_nights": ([e for n in NIGHT[:5] for e in turn(at=n)], [e for n in [*NIGHT[:4], NIGHT[0]] for e in turn(at=n)]),
    "rooster": (turn(at=at(6, 10)), turn(at=at(8, 1))),
    "siesta": (turn(at=at(15, 30)) * 10, turn(at=at(15, 30)) * 9 + turn(at=at(17, 30))),
    "at_once": (turn(wait=50), [*turn(wait=70), *turn(wait=5, auto=True), *turn("b", wait=5)]),
    "last_minute": (turn(wait=24 * 3600 - 30), turn(wait=24 * 3600 - 90)),
    "on_time": (turn() * 50, [*turn() * 49, ev("turn_timed_out", at=NOON + timedelta(minutes=6), auto=True), *turn(at=NOON + timedelta(hours=1)) * 9]),
    "feasts": (turn(at=at(20, day=23, month=6)), turn(at=at(20, day=25, month=6))),
    "first_deed": (buy(STREETS[0]), buy(TRANSIT[0], UTILITY[0])),
    "whole_street": (buy(*G1), buy(*G1[1:])),
    "houses": ([ev("group_built", squares=G2[:2], level=n, cost=1) for n in range(1, 5)] + church(G1[0])[:2], church(G1[0]) + church(G1[1])),
    "church": (church(STREETS[0]), church(STREETS[0])[:4]),
    "council": (buy(*G2) + [e for s in G2 for e in church(s)],
                buy(*G2) + [e for s in G2[:2] for e in church(s)] + [ev("building_sold", square=G2[0], level=4, refund=1)] + church(G2[2])),
    "transports": (buy(*TRANSIT), [*buy(*TRANSIT[:3]), trade(TRANSIT[:1], G1[:1]), *buy(TRANSIT[3])]),
    "utilities": (buy(*UTILITY), buy(UTILITY[0])),
    "dearest": (buy(BY_PRICE[-1]), buy(*BY_PRICE[:5])),
    "cheapest": (buy(BY_PRICE[0]), buy(*BY_PRICE[5:])),
    "rainbow": (buy(*ONE_EACH), buy(*ONE_EACH[1:], *GROUPS[list(GROUPS)[1]], *TRANSIT)),
    "landowner": (buy(*STREETS), buy(*STREETS[1:], *TRANSIT, *UTILITY)),
    "whole_board": (buy(*ALL), buy(*ALL[:-1])),
    "rents": ([rent(5000)] * 2, [rent(5000), rent(5000, payer="a", to="b"), ev("collected", amount=9000, reason="card")]),
    "madrid_rent": ([rent(1000)], [rent(999), ev("collected", amount=2000, reason="card")]),
    "mattress": ([ev("collected", amount=3500, reason="card")], [ev("collected", amount=3499, reason="card")]),
    "close_win": (won_auction(50, ("b", 40)), won_auction(50, ("b", 39)) + won_auction(50)),
    "bargain": (won_auction(10), won_auction(11)),
    "trades": ([trade(G1[:1], G2[:1])], buy(G1[0])),
    "gift": ([trade(G1[:1])], [trade(G1[:1], get_cash=5), trade(get=G1[1:2])]),
    "up_to_the_neck": (buy(*STREETS[:6]) + [ev("mortgaged", square=s, amount=1) for s in STREETS[:5]],
                       buy(*STREETS[:6]) + [e for s in STREETS[:5] for e in (ev("mortgaged", square=s, amount=1), ev("unmortgaged", square=s, amount=1))]),
    "penniless": ([ev("paid", amount=1500, to=None, reason="tax")], [ev("paid", amount=1499, to=None, reason="tax"), ev("bankrupt", creditor="b")]),
    "big_payment": ([rent(1000, "a", "b")], [rent(999, "a", "b"), rent(1200)]),
    "close_loss": (won_auction(50, ("a", 40), player="b"), won_auction(50, ("a", 39), player="b")),
    "boomerang": ([trade(G1[:1], G2[:1]), trade(G2[:1], G1[:1])], [trade(G1[:1], G2[:1]), trade(G2[:1], G1[1:2])]),
    "church_sold": ([*church(G1[0]), ev("debt_pending", **PRAYER), ev("building_sold", square=G1[0], level=4, refund=1)],
                    [*church(G1[0]), ev("building_sold", square=G1[0], level=4, refund=1)]),
    "streetlights": ([ev("streetlights_visited")], [ev("streetlights_visited", "b")]),
    "taxi": ([ev("left_jail", method="fine")] * 4 + [ev("left_jail", method="forced_fine")], [ev("left_jail", method="card")] * 5),
    "first_try": ([ev("went_to_jail", reason="card"), ev("left_jail", method="doubles")],
                  [ev("went_to_jail", reason="card"), ev("stayed_in_jail", attempt=1), ev("left_jail", method="doubles")]),
    "speeding": ([ev("went_to_jail", reason="three_doubles")], [ev("went_to_jail", reason="square")]),
    "tip": ([ev("streetlights_picked", outcome="generous", amount=500, tip=500)], [ev("streetlights_picked", outcome="fair", amount=200, tip=0)]),
    "bad_night": ([ev("streetlights_picked", outcome="beaten", amount=0, tip=0, free=True)], [ev("streetlights_picked", outcome="fair", amount=200, tip=0)]),
    "prayer": ([ev("prayer_started")], [ev("prayer_offered", **PRAYER), ev("prayer_declined")]),
    "answered": ([ev("prayer_answered", **PRAYER)], [ev("prayer_unanswered", **PRAYER)]),
    "unanswered": ([ev("prayer_unanswered", **PRAYER)], [ev("prayer_answered", **PRAYER)]),
    "just_visiting": (go(10) * 5, [ev("went_to_jail", reason="square")] * 5),
    "jail_card": ([ev("left_jail", method="card")], [ev("left_jail", method="fine")]),
    "round_trip": ([*turn(), *go(30, 0)], [*turn(), *go(30), *turn(), *go(0)]),
    "three_transports": (go(5, 15, 25), go(25, 35, 5)),
    "doubles": ([e for n in range(1, 7) for e in turn(dice=(n, n))], [e for n in range(1, 6) for e in turn(dice=(n, n))]),
    "free_lap": ([*buy(*STREETS, player="b"), *go(20, 5, 20, 5)], [*buy(*STREETS, player="b"), *go(20, 5, 20), rent(5, "a", "b"), *go(5, first=20)]),
    "home_church": ([*buy(SQ["default"][1]), *church(SQ["default"][1]), *go(1)], [*buy(SQ["default"][1]), *church(SQ["default"][1])[:4], *go(1)]),
    "ruined": ([ev("bankrupt", "b", creditor="a")], [ev("bankrupt", "b", creditor="c")]),
    "vip": ([ev("streetlights_picked", outcome="generous", amount=2500, tip=2500)], [ev("streetlights_picked", outcome="generous", amount=1500, tip=1500)]),
    "six_seven": (won_auction(67), won_auction(66) + won_auction(68)),
    "new_year": (turn(at=at(0, 10, day=1, month=1), dice=(3, 3)), turn(at=at(1, 10, day=1, month=1), dice=(3, 3))),
    "both_taxes": ([ev("paid", amount=9, to=None, reason="tax", square=SQ["default"][i]) for i in TAXES],
                   [e for i in TAXES for e in (ev("paid", amount=9, to=None, reason="tax", square=SQ["default"][i]), *go(30, 1))]),
    "no_repairs": ([ev("repairs", houses=0, hotels=0, amount=0)], [ev("repairs", houses=1, hotels=0, amount=25)]),
    "tuesday13": (turn(at=at(12, day=13, month=10)), turn(at=at(12, day=13, month=11))),
    "lottery": ([ev("collected", at=at(12, day=22, month=12), amount=5, reason="card")], [ev("collected", at=at(12, day=23, month=12), amount=5, reason="card")]),
    "samain": (turn(at=at(2, day=1, month=11)), turn(at=at(12, day=31, month=10))),
    "palindrome": ([ev("turn_started", turn=1, round=1), rent(276, "a", "b"), ev("collected", amount=-3, reason="x"), ev("turn_started", "b", turn=2, round=1)],
                   [ev("turn_started", turn=1, round=1), rent(276, "a", "b"), ev("collected", amount=-3, reason="x"), rent(5, "a", "b"), ev("turn_started", "b", turn=2, round=1)]),
}


@pytest.mark.parametrize("key", CASES)
def test_from_what_happens_in_a_game(key):
    yes, no = CASES[key]
    assert value(key, played(*yes, finished=False)) == 1
    assert value(key, played(*no, finished=False)) == 0


def test_what_depends_on_the_table_or_the_board():
    everyone = [rent(5, "a", p) for p in ("b", "c", "d")]
    four = ("a", "b", "c", "d")
    assert value("round_on_me", played(*everyone, players=four)) == 1
    assert value("round_on_me", played(*everyone[:2], *go(30, 1), everyone[2], players=four)) == 0  # not in the same lap
    assert value("round_on_me", played(*everyone[:2], players=("a", "b", "c"))) == 0
    out = ev("bankrupt", creditor="b")
    assert value("first_out", played(out, players=four)) == 1
    assert value("first_out", played(ev("bankrupt", "b", creditor="c"), out, players=four)) == 0
    assert value("first_out", played(ev("resigned"), out, players=four)) == 0
    # the campus has flats, not churches
    street = next(s["id"] for s in BOARDS["usc"]["squares"] if s["type"] == "street")
    assert value("flat", played(*church(street), board="usc")) == 1 and value("church", played(*church(street), board="usc")) == 0
    assert value("flat", played(*church(STREETS[0]))) == 0
    # Arco da vella has a second level with a transport and a utility too
    assert value("rainbow", played(*buy(*ONE_EACH, TRANSIT[0], UTILITY[0]))) == 2


def test_hours_at_the_table_do_not_count_the_pauses():
    moves = [ev("dice_rolled", at=NOON + timedelta(minutes=5 * i), dice=[1, 2], doubles=False) for i in range(61)]
    assert value("table_hours", played(*moves, finished=False)) == 1
    slow = [e._replace(at=NOON + timedelta(minutes=11 * i)) for i, e in enumerate(moves * 2)]
    assert value("table_hours", played(*slow, finished=False)) == 0
    assert value("table_hours", played(*[e._replace(auto=True) for e in moves], finished=False)) == 0


def test_turns_played_and_winning_with_few():
    many = [played(*turn() * 500, finished=False, game_id=i) for i in range(10)]
    assert value("iron_seat", many[0]) == 0 and value("iron_seat", *many[:2]) == 1 and value("iron_seat", *many) == 2
    assert value("iron_seat", *[played(*turn(auto=True) * 500, finished=False)] * 2) == 0  # the automatic does not count
    ruin = ev("bankrupt", "b", creditor="a")
    assert [value("fast_lane", played(*turn() * n, ruin)) for n in (61, 60, 40, 25, 1)] == [0, 1, 2, 3, 3]
    assert value("fast_lane", played(*turn() * 20, ruin, won=False)) == 0
    assert value("fast_lane", played(*turn() * 20, ruin), played(*turn() * 90, ruin)) == 3  # the best of them
    left = [e for p in ("b", "c") for e in (ev("resigned", p), ev("bankrupt", p, creditor=None))]
    assert value("fast_lane", played(*turn(), *left)) == 0  # everyone just left


def test_winning_and_losing():
    assert value("winner", played()) == 1 and value("winner", played(won=False)) == 0
    assert value("winner", *[played()] * 10) == 2
    three = [played(start=NOON + timedelta(days=i), game_id=i) for i in range(3)]
    lost = played(won=False, start=NOON + timedelta(days=1, hours=5), game_id=9)
    assert value("streak", *three) == 1 and value("streak", *three, lost) == 0
    assert value("resurrected", played(ev("prayer_offered", **PRAYER))) == 1 and value("resurrected", played()) == 0
    assert value("thrashing", played(worth={"a": 200, "b": 100})) == 1 and value("thrashing", played(worth={"a": 199, "b": 100})) == 0
    assert value("express", played(days=0.1)) == 1 and value("express", played(days=0.6)) == 0
    assert value("marathon", played(days=31, won=False)) == 1 and value("marathon", played(days=29)) == 0
    assert value("machines", played(bots=3)) == 1 and value("machines", played(bots=2)) == 0
    assert value("minimalist", played()) == 1 and value("minimalist", played(*church(STREETS[0])[:1])) == 0
    broke = [*buy(STREETS[0]), ev("mortgaged", square=STREETS[0], amount=1)]
    assert value("comeback", played(*broke)) == 1 and value("comeback", played(*broke, won=False)) == 0
    silver = {"won": False, "worth": {"a": 5, "b": 9, "c": 1}}
    assert value("silver", *[played(**silver, game_id=i) for i in range(3)]) == 1
    assert value("silver", *[played(won=False, worth={"a": 1, "b": 9, "c": 5}, game_id=i) for i in range(3)]) == 0
    # everyone went bankrupt but one: second is who held out longest
    held = [ev("bankrupt", "c", creditor="b"), ev("bankrupt", creditor="b")]
    assert value("silver", *[played(*held, won=False, worth={"b": 9}, game_id=i) for i in range(3)]) == 1
    assert value("silver", *[played(*held[::-1], won=False, worth={"b": 9}, game_id=i) for i in range(3)]) == 0


def test_people_boards_and_the_whole_lot():
    six = tuple("abcdef")
    assert value("full_table", played(players=six, won=False)) == 1 and value("full_table", played(players=six[:5])) == 0
    assert value("inseparable", *[played(finished=False)] * 10) == 1 and value("inseparable", *[played()] * 9) == 0
    assert value("nemesis", *[played(ev("bankrupt", creditor="b"), won=False)] * 3) == 1
    assert value("nemesis", *[played(ev("bankrupt", creditor=p), won=False) for p in "bbc"]) == 0
    assert value("globetrotter", played(), played(board="usc")) == 1 and value("globetrotter", played(), played()) == 0
    everywhere = go(*range(1, 40), 0)
    assert value("tourist", played(*everywhere[:20]), played(*everywhere[20:])) == 1
    assert value("tourist", played(*everywhere[:20]), played(*everywhere[20:], board="usc")) == 0
    deck = [ev("card_drawn", deck="chance", card=c["id"]) for c in BOARDS["default"]["decks"]["chance"]["cards"]]
    assert value("full_deck", played(*deck)) == 1 and value("full_deck", played(*deck[1:])) == 0
    n = len(svc.BY_KEY)
    assert value("full_showcase", got={str(i) for i in range(n // 2)}) == 1 and value("full_showcase", got=set(svc.BY_KEY)) == 2
    assert value("loyal_reader", reacted=50) == 1 and value("front_page", applause=4) == 0


def test_a_card_that_sends_you_back_does_not_start_a_lap():
    back = [*go(5, 15), ev("moved", **{"from": 15, "to": 12, "steps": None}), ev("can_buy", square="x")]
    assert value("three_transports", played(*back, *go(25, first=12))) == 1
    forward = [*go(5, 15), ev("moved", **{"from": 15, "to": 5, "steps": None}), ev("passed_go", amount=200)]
    assert value("three_transports", played(*forward, *go(25, first=5))) == 0
    assert value("three_transports", played(*forward, *go(15, 25, first=5))) == 1


def test_read_at_once_or_bit_by_bit_is_the_same():
    rng = random.Random(3)
    events = [e for yes, no in CASES.values() for e in (*yes, *no)]
    whole = fold(new_facts({}), BOARDS["default"], events, {})
    pieces, i = new_facts({}), 0
    while i < len(events):
        step = rng.randint(1, 30)
        # a card that moves you and its salary always come together
        while i + step < len(events) and events[i + step].kind == "passed_go":
            step += 1
        fold(pieces, BOARDS["default"], events[i:i + step], {})
        i += step
    assert pieces == whole


# ---------------------------------------------------------------- from the worker to the profile


def _achievements(c):
    r = c.get(f"{API}/me/achievements")
    assert r.status_code == 200, r.text
    return r.json()


def _id(c):
    return _me(c)["id"]


def _items(page):
    return {i["key"]: i for f in page["families"] for i in f["items"] if i["key"]}


def _read(db):
    db.expire_all()
    while svc.read_games(db):
        pass


@pytest.fixture
def table(register, db, dice):
    gid, (ana, bea, cris), g = setup_game(register)
    dice.queue = [(1, 2)]
    g = act(ana, gid, "roll", g["version"]).json()["game"]
    act(ana, gid, "buy", g["version"])
    game = db.scalar(select(Game).where(Game.public_id == gid))
    return {"game": game, "ana": ana, "bea": bea, "cris": cris,
            "seat": {p.user.display_name: p for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id == game.id))}}


def test_running_into_somebody_on_the_way_out_has_levels():
    """The first secret ones with more than one level: the encounters of the BoyBerry and their drinks."""
    met, toast = (ev("jail_encounter", tip=100, drink=d) for d in (False, True))
    for n, level in ((0, 0), (1, 1), (2, 1), (3, 2), (9, 2), (10, 3)):
        assert value("team_trakatra", played(*[met] * n, board="boyberry")) == level
        assert value("tipsy", played(*[met] * n, board="boyberry")) == 0
    for n, level in ((1, 1), (3, 2), (5, 3)):
        assert value("tipsy", played(*[toast] * n, board="boyberry")) == level
    assert value("team_trakatra", *[played(toast, board="boyberry", game_id=i) for i in range(3)]) == 2  # over several games


def test_playing_in_galician_counts_since_it_was_chosen():
    early, late = played(*turn() * 30, finished=False), played(*turn(at=NOON + timedelta(days=9)) * 50, finished=False, game_id=2)
    assert value("in_galician", early, late) == 0  # in Spanish
    assert value("in_galician", early, late, gl_since=NOON + timedelta(days=5)) == 1
    assert value("in_galician", early, late, gl_since=NOON + timedelta(days=10)) == 0
    assert value("in_galician", early, played(*turn() * 19, *turn(auto=True) * 9, finished=False, game_id=2), gl_since=NOON) == 0
    assert value("in_galician", *[played(*turn() * 50, finished=False, game_id=i) for i in range(10)], gl_since=NOON) == 2


def test_changing_the_language_starts_the_count_again(register, db):
    c = register("Ana")

    def since():
        db.rollback()  # a new look at the database, not the one from before the request
        return db.scalar(select(User.gl_since).where(User.display_name == "Ana"))

    assert since() is None
    c.patch(f"{API}/me", json={"locale": "gl"})
    first = since()
    assert first is not None
    c.patch(f"{API}/me", json={"locale": "gl", "motto": "ola"})  # the same again changes nothing
    assert since() == first
    c.patch(f"{API}/me", json={"locale": "es"})
    assert since() is None


def test_boyberry_ones_only_count_on_its_board():
    """The squares they name are those, and the same thing on another board gives nothing."""
    names = {s["id"]: s["name"]["es"].lower() for s in BOARDS["boyberry"]["squares"]}
    assert ["taquillas" in names["s10"], "laberinto" in names["s12"], "cuarto oscuro" in names["s20"], "cama redonda" in names["s22"]] == [True] * 4
    where = SQ["boyberry"].index

    def walk(*squares, player="a"):
        path = [where(s) for s in squares]
        return [ev("moved", player, **{"from": a, "to": b, "steps": 1}) for a, b in zip([0, *path], path, strict=False)]

    gloryhole = [*buy("s01"), ev("built", square="s01", level=5, cost=50)]
    fine = [ev("left_jail", method="forced_fine", amount=50)]
    everyone = [e for who in "abc" for e in walk("s22", player=who)]
    cases = {
        "trakatra": ([], None),
        "with_views": (gloryhole, [*buy("s01"), ev("built", square="s01", level=4, cost=50)]),
        "after_hours": (turn(at=at(5, 30)), turn(at=at(6, 1))),
        "closet": (buy("s10"), buy("s11")),
        "overbooking": (everyone, walk("s22")),
        "maze": (fine, [ev("left_jail", method="fine", amount=50)]),
        "full_route": (walk("s10", "s12", "s20", "s22"), walk("s10", "s12", "s20")),
    }
    assert set(cases) == {d.key for d in svc.FAMILIES["boyberry"]}
    for key, (yes, no) in cases.items():
        assert value(key, played(*yes, board="boyberry")) == 1, key
        assert value(key, played(*yes)) == 0, key
        if no is not None:
            assert value(key, played(*no, board="boyberry")) == 0, key
    assert value("trakatra", played(board="boyberry", won=False)) == 0
    assert value("church", played(*gloryhole, board="boyberry")) == 0


def test_the_list_makes_sense():
    keys = [d.key for defs in svc.FAMILIES.values() for d in defs]
    assert len(keys) == len(set(keys)) and all(len(k) <= 30 for k in keys)
    assert all(k in svc.BY_KEY and lv <= len(svc.BY_KEY[k].levels) for k, lv in svc.PRIZES)
    assert len(set(svc.PRIZES.values())) == len(svc.PRIZES)
    covered = {*CASES, "round_on_me", "first_out", "flat", "table_hours", "iron_seat", "fast_lane", "winner", "streak", "resurrected",
               "thrashing", "express", "marathon", "machines", "minimalist", "comeback", "silver", "full_table", "inseparable",
               "nemesis", "globetrotter", "tourist", "full_deck", "full_showcase", "loyal_reader", "front_page",
               "team_trakatra", "tipsy", "in_galician",
               *(d.key for d in svc.FAMILIES["boyberry"])}
    assert covered == set(keys)  # a new achievement comes with its test


def test_playing_claiming_and_wearing_the_prize(table, db):
    ana = table["ana"]
    assert _achievements(ana)["got"] == 0
    _read(db)
    page = _achievements(ana)
    deed = _items(page)["first_deed"]
    waiting = sum(1 for i in _items(page).values() if i["claim"])
    assert ana.get(f"{API}/me").json()["to_claim"] == waiting > 0
    assert deed["level"] == 1 and deed["claim"] == [1] and deed["at"] and not page["reading"]
    # a move that was not read yet is read next time, without starting again
    row = db.get(GameFeats, table["game"].id)
    assert row.rev == REV and row.version == table["game"].version
    before = row.seq
    seat = table["seat"]["Ana"]
    db.add(GameEvent(game_id=table["game"].id, seq=before + 1, turn_number=1, participant_id=seat.id, kind="prayer_started",
                     payload={"player": seat.engine_id}, created_at=utcnow()))
    table["game"].version += 1
    db.commit()
    _read(db)
    assert db.get(GameFeats, table["game"].id).seq == before + 1
    item = _items(_achievements(ana))["prayer"]
    assert item["claim"] == [1] and item["prizes"] == [{"kind": "title", "id": "believer", "level": 1}]
    # not claimed yet: it cannot be worn nor shown
    for body in ({"title": "believer"}, {"showcase": ["prayer"]}, {"frame": "gold"}):
        assert ana.patch(f"{API}/me", json=body).status_code == 403
    r = ana.post(f"{API}/me/achievements/claim", json={"keys": ["prayer"]})
    assert r.status_code == 200 and r.json()["prizes"] == [{"kind": "title", "id": "believer"}]
    assert r.json()["page"]["wear"]["titles"] == ["believer"]
    assert ana.post(f"{API}/me/achievements/claim", json={"keys": ["prayer"]}).status_code == 409
    assert ana.patch(f"{API}/me", json={"title": "believer", "showcase": ["prayer"]}).json()["title"] == "believer"
    me = ana.get(f"{API}/me/profile").json()
    assert me["person"]["title"] == "believer" and [m["key"] for m in me["medals"]["showcase"]] == ["prayer"]
    assert ana.patch(f"{API}/me", json={"title": ""}).json()["title"] is None
    # all the rest at once
    left = _achievements(ana)
    n = sum(len(i["claim"]) for i in _items(left).values())
    assert n and ana.post(f"{API}/me/achievements/claim", json={}).status_code == 200
    assert not any(i["claim"] for i in _items(_achievements(ana)).values()) and ana.get(f"{API}/me").json()["to_claim"] == 0
    assert ana.get(f"{API}/me/profile").json()["medals"]["count"] == left["got"]
    # what is reached stays, and is in the export; deleting the account takes it away
    export = ana.get(f"{API}/me/export").json()
    assert {a["achievement"] for a in export["achievements"]} == set(k for k, i in _items(left).items() if i["level"])
    assert ana.request("DELETE", f"{API}/me", json={"password": PASSWORD}).status_code == 204
    db.expire_all()
    ids = set(db.scalars(select(User.id)))
    assert set(db.scalars(select(Achievement.user_id))) <= ids


def test_the_games_of_before_do_not_make_the_news(table, db):
    ana, bea = table["ana"], table["bea"]
    _befriend(ana, bea)
    db.execute(User.__table__.update().values(feats_rev=0))
    db.commit()
    assert _achievements(ana)["reading"]
    _read(db)
    assert _items(_achievements(ana))["first_deed"]["claim"] == [1] and not _achievements(ana)["reading"]
    assert [n for n in bea.get(f"{API}/me/plaza").json()["news"] if n["kind"] == "achievement"] == []


def _give(db, who, key, level=1, **more):
    a = Achievement(user_id=who, key=key, level=level, **more)
    db.add(a)
    db.commit()
    return a


def test_a_secret_one_does_not_say_its_name(table, db):
    ana, bea = table["ana"], table["bea"]
    _befriend(ana, bea)
    a = _give(db, _id(ana), "vip", claimed_at=utcnow())
    assert "vip" not in bea.get(f"{API}/me/achievements").text
    seen = bea.get(f"{API}/friends/{_id(ana)}/profile")
    assert "vip" not in seen.text and seen.json()["medals"]["all"] == [
        {"key": None, "secret": True, "level": 1, "of": None, "family": "secret"}]
    home = bea.get(f"{API}/me/plaza")
    news = next(n for n in home.json()["news"] if n["kind"] == "achievement")
    assert news["achievement"] == {"key": None, "secret": True, "detail": None} and "vip" not in home.text and news["id"] == f"a{a.id}"
    # once you have it too, you see it
    _give(db, _id(bea), "vip")
    assert bea.get(f"{API}/friends/{_id(ana)}/profile").json()["medals"]["showcase"][0]["key"] == "vip"
    # of the ones you can see, how far they go and where they belong
    _give(db, _id(ana), "houses", level=2, claimed_at=utcnow())
    told = bea.get(f"{API}/friends/{_id(ana)}/profile").json()["medals"]["all"]
    assert {"key": "houses", "secret": False, "level": 2, "of": 3, "family": "bricks"} in told
    # (said without the games: it has to match the goals, some of which depend on the boards)
    assert all(len(i["goals"]) == len(svc.BY_KEY[k].levels) for k, i in _items(_achievements(ana)).items())
    # with several levels too: whoever does not have it reads neither its name nor how far it goes
    _give(db, _id(ana), "team_trakatra", level=2, claimed_at=utcnow())
    for path in ("/me/achievements", f"/friends/{_id(ana)}/profile", "/me/plaza"):
        assert "team_trakatra" not in bea.get(f"{API}{path}").text
    mine = _items(_achievements(ana))["team_trakatra"]
    assert (mine["secret"], mine["level"], mine["goals"]) == (True, 2, [1, 3, 10])


def test_reactions_and_what_is_hidden(table, db, register):
    ana, bea = table["ana"], table["bea"]
    _befriend(ana, bea)
    dora = register("Dora")
    a = _give(db, _id(ana), "church")
    url = f"{API}/me/news/a{a.id}/reaction"
    assert dora.put(url, json={"kind": "viva"}).status_code == 404  # not a friend of hers
    assert ana.put(url, json={"kind": "viva"}).status_code == 404  # her own
    assert bea.put(url, json={"kind": "viva"}).json()["viva"] == 1
    assert bea.put(url, json={"kind": "jaja"}).json() == {"viva": 0, "jaja": 1, "pesame": 0, "mine": "jaja"}
    assert bea.put(f"{API}/me/news/x1/reaction", json={"kind": "viva"}).status_code == 422
    for i in range(4):
        other = register(f"Outra{i}")
        _befriend(ana, other)
        assert other.put(url, json={"kind": "viva"}).status_code == 200
    db.expire_all()
    assert "front_page" in set(db.scalars(select(Achievement.key).where(Achievement.user_id == _id(ana))))
    ana.patch(f"{API}/me", json={"profile_hidden": ["medals"]})
    assert bea.put(url, json={"kind": "viva"}).status_code == 404
    assert bea.get(f"{API}/friends/{_id(ana)}/profile").json()["medals"] is None
    assert not any(n["kind"] == "achievement" for n in bea.get(f"{API}/me/plaza").json()["news"])


def test_almost_there(table, db):
    _read(db)
    row = db.get(GameFeats, table["game"].id)
    data = {**row.data}
    pid = table["seat"]["Ana"].engine_id
    data["seats"] = {**data["seats"], pid: {**data["seats"][pid], "n": {"trades": 8, "taxi": 2, "vip": 0, "siesta": 6}}}
    row.data = data
    db.commit()
    _give(db, _id(table["ana"]), "trades")
    found = table["ana"].get(f"{API}/me/profile").json()["almost"]
    assert found == [{"key": "trades", "value": 8, "goal": 10}, {"key": "siesta", "value": 6, "goal": 10}]
    assert table["ana"].get(f"{API}/me/plaza").json()["almost"] == found
