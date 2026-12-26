"""What each player has done in a game, read from its events (v3, for the achievements).

Pure: no database. `fold(facts, board, events, zones)` goes through the events once and keeps, for each
seat, plain JSON facts that `services/achievements.py` adds up over all of a player's games. The facts
can be saved half way and continued with the next events, so a game never has to be read again.

Facts of a seat (`seats[engine_id]`):
- `n`: things that are counted and added up over the games (rents, houses, nights...)
- `top`: the most reached at once (churches, cash...)
- `all`: things that are collected without repeats (days, squares, cards...)
- `at`: when each of those first happened, to tell it («jugaste un turno a las 3:12»)
- the rest (cash, the lap under way...) is only the state needed to go on reading.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple
from zoneinfo import ZoneInfo

from ..models import FEATS_REV

# Bump (in models.py) when the facts or the list of achievements change: every game is read again
# from its first event, and what comes up for the first time does not make the news.
REV = FEATS_REV

TOP_LEVEL = 5  # a church, or what each board has instead
LONG_PAUSE = 10 * 60  # between two moves of yours: longer than this, you were not at the table
CLOSE_BID = 10
BIG_PAYMENT = 1000
VIP_TIP = 2500
SIX_SEVEN = 67

# what somebody does with their own hands on their turn (and not the server for them)
MOVES = {"dice_rolled", "bought", "declined", "built", "group_built", "building_sold", "mortgaged", "unmortgaged",
         "streetlights_visited", "streetlights_picked", "prayer_started", "prayer_declined"}


class Ev(NamedTuple):
    """The part of a GameEvent that matters here."""

    kind: str
    payload: dict[str, Any]
    auto: bool
    at: datetime  # UTC, without a zone, as in the database


def new_facts(settings: dict[str, Any]) -> dict[str, Any]:
    rules = settings.get("rules") or {}
    return {
        "cash": int(rules.get("starting_cash", 1500)),
        "minutes": int(settings.get("turn_timeout_minutes", 24 * 60)),
        "sq": {},  # square → [owner, level, mortgaged]
        "bids": {},  # open auctions → minimum bid
        "turn": None,  # [player, when it started, moved already]
        "outs": [],  # who went bankrupt, in order
        "landing": None,  # [player, position]: a move still to be placed in this lap or the next
        "seats": {},
    }


def _new_seat(cash: int) -> dict[str, Any]:
    return {"n": {}, "top": {}, "all": {}, "at": {}, "cash": cash, "tries": 0, "debt": False, "last": None,
            "gave": [], "doubles": [], "from_go": False, "lap": None, "out": False}


def _new_lap(started_sold: bool) -> dict[str, Any]:
    """From one pass through «Salida» to the next."""
    return {"transit": [], "tax": [], "paid_to": [], "paid": False, "sold": started_sold}


class _Board:
    def __init__(self, snapshot: dict[str, Any]) -> None:
        self.squares = snapshot["squares"]
        self.id = snapshot["id"]
        self.churches = snapshot.get("voice", "default") == "default"  # the campus has flats instead
        self.flats = snapshot.get("voice") == "usc"
        self.by_id = {s["id"]: s for s in self.squares}
        self.streets = {s["id"] for s in self.squares if s["type"] == "street"}
        self.transit = {s["id"] for s in self.squares if s["type"] == "transit"}
        self.utility = {s["id"] for s in self.squares if s["type"] == "utility"}
        self.ownable = self.streets | self.transit | self.utility
        self.group = {s["id"]: s["group"] for s in self.squares if s["type"] == "street"}
        self.groups: dict[str, set[str]] = {}
        for sid, group in self.group.items():
            self.groups.setdefault(group, set()).add(sid)
        prices = [self.by_id[s]["price"] for s in self.streets]
        self.dearest = {s for s in self.streets if self.by_id[s]["price"] == max(prices)}
        self.cheapest = {s for s in self.streets if self.by_id[s]["price"] == min(prices)}
        self.go = next((i for i, s in enumerate(self.squares) if s["type"] == "go"), 0)
        self.jail = next((i for i, s in enumerate(self.squares) if s["type"] == "jail"), -1)


class _Reader:
    def __init__(self, facts: dict[str, Any], board: _Board, zones: dict[str, str]) -> None:
        self.f, self.b, self.zones = facts, board, zones
        self.at = datetime.min
        self.auto = False

    # ---------------------------------------------------------------- keeping the facts

    def seat(self, pid: str) -> dict[str, Any]:
        if pid not in self.f["seats"]:
            self.f["seats"][pid] = _new_seat(self.f["cash"])
        return self.f["seats"][pid]

    def count(self, pid: str, key: str, n: int = 1) -> None:
        s = self.seat(pid)
        s["n"][key] = s["n"].get(key, 0) + n
        s["at"].setdefault(key, self.at.isoformat())

    def top(self, pid: str, key: str, n: int) -> None:
        s = self.seat(pid)
        if n > s["top"].get(key, 0):
            s["top"][key] = n
            s["at"].setdefault(key, self.at.isoformat())

    def collect(self, pid: str, key: str, what: str) -> None:
        s = self.seat(pid)
        if what not in s["all"].setdefault(key, []):
            s["all"][key].append(what)
            s["at"].setdefault(key, self.at.isoformat())

    def local(self, pid: str) -> datetime:
        zone = ZoneInfo(self.zones.get(pid) or "Europe/Madrid")
        return self.at.replace(tzinfo=UTC).astimezone(zone)

    # ---------------------------------------------------------------- money and properties

    def money(self, pid: str | None, amount: int) -> None:
        if not pid or not amount:
            return
        s = self.seat(pid)
        s["cash"] += amount
        if amount > 0:
            self.top(pid, "cash", s["cash"])
        elif s["cash"] == 0 and not s["out"]:
            self.count(pid, "penniless")

    def owned(self, pid: str) -> set[str]:
        return {sid for sid, (owner, _, _) in self.f["sq"].items() if owner == pid}

    def give(self, sid: str, pid: str | None) -> None:
        if pid is None:
            self.f["sq"].pop(sid, None)
            return
        _, level, mortgaged = self.f["sq"].get(sid) or (None, 0, False)
        self.f["sq"][sid] = [pid, level, mortgaged]

    def prop(self, sid: str) -> list[Any]:
        return self.f["sq"].setdefault(sid, [None, 0, False])

    def estate(self, pid: str) -> None:
        """After getting something: what they have now, all at once."""
        b, mine = self.b, self.owned(pid)
        streets = mine & b.streets
        if any(group <= mine for group in b.groups.values()):
            self.count(pid, "group")
        self.top(pid, "transit", len(mine & b.transit))
        self.top(pid, "utility", len(mine & b.utility))
        self.top(pid, "streets", len(streets))
        self.top(pid, "squares", len(mine))
        colours = len({b.group[s] for s in streets})
        self.top(pid, "colours", colours)
        if colours == len(b.groups) and mine & b.transit and mine & b.utility:
            self.count(pid, "one_of_each")
        if streets == b.streets:
            self.count(pid, "all_streets")
        if mine == b.ownable:
            self.count(pid, "all_board")

    def mortgages(self, pid: str) -> None:
        mine = self.owned(pid)
        self.top(pid, "mortgaged", sum(1 for s in mine if self.prop(s)[2]))
        streets = mine & self.b.streets
        if streets and all(self.prop(s)[2] for s in streets):
            self.count(pid, "all_mortgaged")

    def bought(self, pid: str, sid: str) -> None:
        self.give(sid, pid)
        self.count(pid, "buys")
        if sid in self.b.streets:
            self.count(pid, "street")
        if sid in self.b.dearest:
            self.count(pid, "dearest")
        if sid in self.b.cheapest:
            self.count(pid, "cheapest")
        self.collect(pid, "bought", sid)
        self.estate(pid)

    def raised(self, pid: str, sid: str, level: int) -> None:
        self.prop(sid)[1] = level
        self.count(pid, "built")
        if level < TOP_LEVEL:
            self.count(pid, "houses")
            return
        self.count(pid, "top_level")
        if self.b.churches:
            self.count(pid, "church")
            self.top(pid, "churches", sum(1 for s in self.owned(pid) if self.prop(s)[1] == TOP_LEVEL))
        elif self.b.flats:
            self.count(pid, "flat")

    def all_sold(self) -> bool:
        owned = {sid for sid, (owner, _, _) in self.f["sq"].items() if owner}
        return self.b.streets <= owned

    # ---------------------------------------------------------------- moving

    def new_lap(self, pid: str) -> None:
        s = self.seat(pid)
        lap = s["lap"]
        if lap and lap["sold"] and not lap["paid"]:
            self.count(pid, "free_lap")
        s["lap"] = _new_lap(self.all_sold())

    def landed(self, pid: str, position: int) -> None:
        s, square = self.seat(pid), self.b.squares[position]
        sid = square["id"]
        self.collect(pid, "landed", sid)
        if position == self.b.jail:
            self.count(pid, "just_visiting")
        lap = s["lap"]
        if lap and sid in self.b.transit and sid not in lap["transit"]:
            lap["transit"].append(sid)
            if len(lap["transit"]) == 3:
                self.count(pid, "three_transports")
        owner, level, _ = self.f["sq"].get(sid) or (None, 0, False)
        if owner == pid and level == TOP_LEVEL and self.b.churches:
            self.count(pid, "home_church")

    # ---------------------------------------------------------------- the clock

    def hand(self, pid: str) -> None:
        """They have just done something themselves: the time of day, and how long it took them."""
        s = self.seat(pid)
        if s["last"]:
            gap = (self.at - datetime.fromisoformat(s["last"])).total_seconds()
            if 0 < gap <= LONG_PAUSE:
                self.count(pid, "seconds", int(gap))
        s["last"] = self.at.isoformat()
        turn = self.f["turn"]
        if not turn or turn[0] != pid or turn[2]:
            return
        turn[2] = True
        waited = (self.at - datetime.fromisoformat(turn[1])).total_seconds()
        if waited < 60:
            self.count(pid, "at_once")
        if self.f["minutes"] * 60 - 60 < waited <= self.f["minutes"] * 60 + 30:
            self.count(pid, "last_minute")
        here = self.local(pid)
        day, hour = here.date(), here.hour
        if 2 <= hour < 5:
            self.count(pid, "night")
            s["at"].setdefault("night_hour", f"{hour}:{here.minute:02d}")
            self.collect(pid, "nights", day.isoformat())
        if 2 <= hour < 6:
            self.count(pid, "after")
        if 6 <= hour < 8:
            self.count(pid, "dawn")
        if 15 <= hour < 17:
            self.count(pid, "siesta")
        feast = {(6, 23): "xoan", (6, 24): "xoan", (7, 25): "santiago", (12, 31): "fin"}.get((day.month, day.day))
        if feast:
            self.collect(pid, "feasts", feast)
        if day.weekday() == 1 and day.day == 13:
            self.count(pid, "tuesday13")
        evening = (here - timedelta(hours=6)).date()  # until six in the morning it is still the night before
        if (evening.month, evening.day) == (10, 31) and (hour >= 20 or hour < 6):
            self.count(pid, "samain")

    # ---------------------------------------------------------------- one event

    def read(self, e: Ev) -> None:
        self.at, self.auto = e.at, e.auto
        p = e.payload
        pid = p.get("player")
        self.place_landing(crossed=e.kind == "passed_go")
        by_hand = e.kind in MOVES or (e.kind == "left_jail" and p.get("method") in ("fine", "card"))
        if pid and by_hand and not e.auto and not p.get("forced"):
            self.hand(pid)
        step = getattr(self, f"on_{e.kind}", None)
        if step:
            step(pid, p)

    def on_game_started(self, _pid: None, p: dict[str, Any]) -> None:
        for who in p.get("order") or []:
            self.seat(who)["lap"] = _new_lap(False)

    def on_turn_started(self, pid: str, p: dict[str, Any]) -> None:
        before = self.f["turn"]
        if before:
            s = self.seat(before[0])
            text = str(s["cash"])
            if not s["out"] and len(text) == 4 and text == text[::-1]:
                self.count(before[0], "palindrome")
                s["at"].setdefault("palindrome_cash", s["cash"])
        s = self.seat(pid)
        self.f["turn"] = [pid, self.at.isoformat(), False]
        s["from_go"] = s.get("pos", self.b.go) == self.b.go

    def on_turn_timed_out(self, pid: str, p: dict[str, Any]) -> None:
        self.seat(pid).setdefault("late", []).append(int(self.at.replace(tzinfo=UTC).timestamp()))
        if self.f["turn"]:
            self.f["turn"][2] = True

    def on_dice_rolled(self, pid: str, p: dict[str, Any]) -> None:
        s = self.seat(pid)
        self.count(pid, "rolls")
        self.count(pid, f"sum:{sum(p['dice'])}")
        turn = self.f["turn"]
        if turn and turn[0] == pid and len(turn) == 3:  # the first roll of the turn: one more turn played
            turn.append(True)
            self.count(pid, "turns")
            if not self.auto:
                s.setdefault("turns", []).append(int(self.at.replace(tzinfo=UTC).timestamp()))
        if not p.get("doubles"):
            return
        self.count(pid, "rolled_doubles")
        die = str(p["dice"][0])
        self.collect(pid, "doubles", die)
        here = self.local(pid)
        if not self.auto and (here.month, here.day, here.hour) == (1, 1, 0):
            self.count(pid, "new_year")

    def on_moved(self, pid: str, p: dict[str, Any]) -> None:
        s = self.seat(pid)
        s["pos"] = p["to"]
        # with a number of steps, «Salida» is crossed when the count starts again. A card that sends you
        # somewhere may also send you backwards: only the salary, in the next event, tells which
        if p.get("steps"):
            self.arrive(pid, p["to"], crossed=p["steps"] > 0 and p["to"] <= p["from"])
        else:
            self.f["landing"] = [pid, p["to"]]

    def arrive(self, pid: str, position: int, crossed: bool) -> None:
        if crossed:
            self.new_lap(pid)
            if position == self.b.go and self.seat(pid)["from_go"]:
                self.count(pid, "round_trip")
        self.landed(pid, position)

    def place_landing(self, crossed: bool) -> None:
        if self.f["landing"]:
            pid, position = self.f["landing"]
            self.f["landing"] = None
            self.arrive(pid, position, crossed)

    def on_passed_go(self, pid: str, p: dict[str, Any]) -> None:
        self.money(pid, int(p.get("amount") or 0))
        self.count(pid, "salary", int(p.get("amount") or 0))

    def on_bought(self, pid: str, p: dict[str, Any]) -> None:
        self.money(pid, -int(p["price"]))
        self.bought(pid, p["square"])

    def on_built(self, pid: str, p: dict[str, Any]) -> None:
        self.money(pid, -int(p["cost"]))
        self.raised(pid, p["square"], int(p["level"]))

    def on_group_built(self, pid: str, p: dict[str, Any]) -> None:
        self.money(pid, -int(p["cost"]))
        for sid in p["squares"]:
            self.raised(pid, sid, int(p["level"]))

    def on_building_sold(self, pid: str, p: dict[str, Any]) -> None:
        s, prop = self.seat(pid), self.prop(p["square"])
        if prop[1] == TOP_LEVEL and self.b.churches and (s["debt"] or p.get("forced")):
            self.count(pid, "church_sold")
        prop[1] = int(p["level"])
        self.money(pid, int(p["refund"]))

    def on_mortgaged(self, pid: str, p: dict[str, Any]) -> None:
        self.prop(p["square"])[2] = True
        self.count(pid, "mortgages")
        self.money(pid, int(p["amount"]))
        self.mortgages(pid)

    def on_unmortgaged(self, pid: str, p: dict[str, Any]) -> None:
        self.prop(p["square"])[2] = False
        self.money(pid, -int(p["amount"]))

    def on_mortgage_interest_paid(self, pid: str, p: dict[str, Any]) -> None:
        # after a bankruptcy the same amount was already told in a `paid`
        if not self.f.pop("interest_told", False):
            self.money(pid, -int(p["amount"]))

    def on_auction_opened(self, _pid: str | None, p: dict[str, Any]) -> None:
        self.f["bids"][p["auction"]] = p.get("min_bid")

    def on_auction_no_sale(self, _pid: None, p: dict[str, Any]) -> None:
        self.f["bids"].pop(p.get("auction"), None)

    def on_auction_won(self, pid: str, p: dict[str, Any]) -> None:
        price = int(p["price"])
        self.money(pid, -price)
        self.count(pid, "auctions")
        if price == self.f["bids"].pop(p.get("auction"), None):
            self.count(pid, "bargain")
        if price == SIX_SEVEN:
            self.count(pid, "six_seven")
        others = [b for b in p.get("bids") or [] if b["player"] != pid and b["amount"] <= price]
        if others and price - max(b["amount"] for b in others) <= CLOSE_BID:
            self.count(pid, "close_win")
        for b in others:
            if price - b["amount"] <= CLOSE_BID:
                self.count(b["player"], "close_loss")
        self.bought(pid, p["square"])

    def on_trade_executed(self, pid: str, p: dict[str, Any]) -> None:
        to = p["to"]
        gives = {"cash": int(p.get("give_cash") or 0), "sq": p.get("give_squares") or [], "cards": int(p.get("give_jail_cards") or 0)}
        gets = {"cash": int(p.get("receive_cash") or 0), "sq": p.get("receive_squares") or [],
                "cards": int(p.get("receive_jail_cards") or 0)}
        for who, given, got in ((pid, gives, gets), (to, gets, gives)):
            self.count(who, "trades")
            if any(given.values()) and not any(got.values()):
                self.count(who, "gifts")
            s = self.seat(who)
            if set(got["sq"]) & set(s["gave"]):
                self.count(who, "boomerang")
            s["gave"] = sorted((set(s["gave"]) | set(given["sq"])) - set(got["sq"]))
        for sid in gives["sq"]:
            self.give(sid, to)
        for sid in gets["sq"]:
            self.give(sid, pid)
        self.money(pid, gets["cash"] - gives["cash"])
        self.money(to, gives["cash"] - gets["cash"])
        for who in (pid, to):
            self.estate(who)
            self.mortgages(who)

    def on_debt_pending(self, pid: str, p: dict[str, Any]) -> None:
        self.seat(pid)["debt"] = True

    def on_paid(self, pid: str, p: dict[str, Any]) -> None:
        s, amount, to, reason = self.seat(pid), int(p["amount"]), p.get("to"), p.get("reason")
        s["debt"] = False
        self.f["interest_told"] = reason == "mortgage_interest"
        self.money(pid, -amount)
        self.money(to, amount)
        if amount >= BIG_PAYMENT:
            self.count(pid, "big_payment")
        lap = s["lap"]
        if lap:
            lap["paid"] = True
        if reason == "rent" and to:
            self.count(to, "rent", amount)
            self.count(pid, "rent_paid", amount)
            self.top(to, "top_rent", amount)
            if lap and to not in lap["paid_to"]:
                lap["paid_to"].append(to)
                others = {k for k, o in self.f["seats"].items() if k != pid and not o["out"]}
                if len(self.f["seats"]) >= 4 and len(others) >= 3 and others <= set(lap["paid_to"]):
                    self.count(pid, "round_on_me")
        if reason == "tax":
            self.count(pid, "taxes", amount)
        if reason == "tax" and lap and p.get("square") not in lap["tax"]:
            lap["tax"].append(p.get("square"))
            if len(lap["tax"]) == 2:
                self.count(pid, "both_taxes")

    def on_collected(self, pid: str, p: dict[str, Any]) -> None:
        self.money(pid, int(p["amount"]))
        here = self.local(pid)
        if p.get("reason") == "card" and (here.month, here.day) == (12, 22):
            self.count(pid, "lottery")

    def on_repairs(self, pid: str, p: dict[str, Any]) -> None:
        if not p.get("houses") and not p.get("hotels"):
            self.count(pid, "no_repairs")

    def on_card_drawn(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "cards")
        self.collect(pid, f"cards:{p['deck']}", p["card"])

    def on_went_to_jail(self, pid: str, p: dict[str, Any]) -> None:
        s = self.seat(pid)
        s["pos"], s["tries"] = self.b.jail, 0
        self.count(pid, "jailed")
        if p.get("reason") == "three_doubles":
            self.count(pid, "three_doubles")

    def on_stayed_in_jail(self, pid: str, p: dict[str, Any]) -> None:
        self.seat(pid)["tries"] += 1

    def on_left_jail(self, pid: str, p: dict[str, Any]) -> None:
        s, method = self.seat(pid), p.get("method")
        if method in ("fine", "forced_fine"):
            self.count(pid, "taxi")
        if method == "forced_fine":
            self.count(pid, "lost_in_maze")
        if method == "card":
            self.count(pid, "jail_card")
        if method == "doubles":
            self.count(pid, "jail_doubles")
        if method == "doubles" and s["tries"] == 0:
            self.count(pid, "first_try")
        s["tries"] = 0

    def on_jail_encounter(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "encounters")
        self.money(pid, int(p["tip"]))
        if p.get("drink"):
            self.count(pid, "drinks")

    def on_streetlights_offered(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "streetlights")
        self.count(pid, "hopeless")

    def on_streetlights_visited(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "streetlights")

    def on_streetlights_picked(self, pid: str, p: dict[str, Any]) -> None:
        tip = int(p.get("tip") or 0)
        if tip:
            self.count(pid, "tip")
        if tip >= VIP_TIP:
            self.count(pid, "vip")
        if p.get("outcome") in ("beaten", "robbed"):
            self.count(pid, "bad_night")
        if p.get("free") and p.get("outcome") in ("beaten", "robbed"):
            self.money(pid, -self.seat(pid)["cash"])
            if p["outcome"] == "robbed":
                for sid in self.owned(pid):
                    self.prop(sid)[1:] = [0, True]
                self.mortgages(pid)
        else:
            self.money(pid, int(p.get("amount") or 0))

    def on_prayer_offered(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "hopeless")

    def on_prayer_started(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "prayers")

    def on_prayer_answered(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "answered")
        self.money(p.get("to"), int(p.get("amount") or 0))

    def on_prayer_unanswered(self, pid: str, p: dict[str, Any]) -> None:
        self.count(pid, "unanswered")

    def on_bankrupt(self, pid: str, p: dict[str, Any]) -> None:
        s, creditor = self.seat(pid), p.get("creditor")
        self.f["outs"].append(pid)
        if len(self.f["outs"]) == 1 and len(self.f["seats"]) >= 4 and not s.get("resigned"):
            self.count(pid, "first_out")
        s["out"], s["cash"], s["debt"] = True, 0, False
        for sid in self.owned(pid):
            self.prop(sid)[1] = 0
            self.give(sid, creditor)
        if creditor:
            self.count(creditor, "ruined")
            s["ruined_by"] = creditor
            self.money(creditor, int(p.get("cash_transferred") or 0))
            self.estate(creditor)
            self.mortgages(creditor)

    def on_resigned(self, pid: str, p: dict[str, Any]) -> None:
        self.seat(pid)["resigned"] = True

    def on_game_finished(self, _pid: str | None, p: dict[str, Any]) -> None:
        self.f["worth"] = p.get("net_worth") or {}
        self.f["end"] = p.get("reason")


def fold(facts: dict[str, Any], board: dict[str, Any], events: Iterable[Ev], zones: dict[str, str]) -> dict[str, Any]:
    """Read these events, which go right after the ones already read. Changes and returns `facts`."""
    reader = _Reader(facts, _Board(board), zones)
    if "board" not in facts:
        decks = board.get("decks") or {}
        facts["board"] = {"id": board["id"], "size": len(board["squares"]),
                          "decks": {k: len(d["cards"]) for k, d in decks.items()}}
    for e in events:
        reader.read(e)
    reader.place_landing(crossed=False)
    return facts
