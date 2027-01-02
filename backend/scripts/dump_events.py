"""Write frontend/src/lib/fixtures/events.json: real engine events, a few of each kind.

Random bots play games on every board (auctions resolved with random sealed bids, the odd
trade accepted), and up to a few examples of each event variant are kept. The frontend's unit
tests turn every one of them into a sentence in every language (nothing untranslated, no
"undefined" or "NaN"). backend/tests/test_event_fixture.py fails when the engine emits a kind
the fixture does not have yet: run this again then.

    cd backend && python scripts/dump_events.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from ptaspoly_engine import (
    SYSTEM_PLAYER,
    Action,
    ActionType,
    Bid,
    FixedDice,
    InvalidAction,
    Phase,
    Rules,
    SeededDice,
    TradeOffer,
    allowed_actions,
    apply_action,
    list_boards,
    load_board,
    new_game,
)
from ptaspoly_engine.engine import IDOLS

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
OUT = ROOT / "frontend" / "src" / "lib" / "fixtures" / "events.json"
PER_VARIANT = 3


def variant(ev) -> str:
    """kind plus the field that changes the sentence (reason, forced...)."""
    d = ev.data
    if ev.kind == "repairs":  # nothing built (nothing to pay) and a real bill read differently
        return "repairs.free" if not d["amount"] else "repairs.billed"
    if ev.kind == "group_built":  # the whole group or only the streets behind, houses or churches
        return f"group_built.{len(d['squares'])}.{'top' if d['level'] == 5 else 'house'}"
    extra = d.get("reason") or d.get("method") or d.get("outcome") or ("forced" if d.get("forced") else "")
    if ev.kind == "jail_encounter":
        extra = f"{d['tip']}.{'drink' if d['drink'] else 'dry'}"
    if d.get("free"):  # a night out by choice reads differently from a rescue
        extra = f"free.{extra}"
    if d.get("at_once"):  # God answering the last two
        extra = "at_once"
    if d.get("idol"):  # at the BoyBerry it is an idol who answers
        extra = f"{extra}.{d['idol']}".lstrip(".")
    return f"{ev.kind}.{extra}" if extra else ev.kind


def play(board, seed: int, keep: dict[str, list]) -> None:
    rng, dice = random.Random(seed), SeededDice(seed)
    players = [f"p{i}" for i in range(rng.randint(2, 5))]
    rules = Rules(max_rounds=40, limited_buildings=seed % 2 == 0, streetlights=seed % 3 == 0)
    result = new_game(board, players, rules, dice)
    state = result.state

    def record(events):
        for ev in events:
            bucket = keep.setdefault(variant(ev), [])
            if len(bucket) < PER_VARIANT:
                bucket.append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})

    record(result.events)
    for _ in range(4000):
        if state.finished:
            break
        # close open auctions with random sealed bids (not at once: someone may land on the square meanwhile)
        for key in list(getattr(state, "auctions", {}) or {}):
            if rng.random() < 0.6:
                continue
            bidders = [p.id for p in state.players if not p.bankrupt]
            bids = [Bid(player=p, amount=rng.randint(10, 300), order=i) for i, p in enumerate(bidders) if rng.random() < 0.7]
            try:
                r = apply_action(board, state, Action(type=ActionType.RESOLVE_AUCTION, player=SYSTEM_PLAYER, auction=key, bids=bids), dice)
                state = r.state
                record(r.events)
            except InvalidAction:
                pass
        pid = state.current_player.id
        # now and then, a trade between the current player and someone else
        if rng.random() < 0.03:
            other = rng.choice([p.id for p in state.players if p.id != pid and not p.bankrupt] or [pid])
            if other != pid:
                offer = TradeOffer(
                    from_player=other, to_player=pid,
                    give_cash=rng.choice([0, 50, 120]), give_squares=rng.sample(state.owned_by(other), k=min(1, len(state.owned_by(other)))),
                    receive_cash=rng.choice([0, 30]), receive_squares=rng.sample(state.owned_by(pid), k=min(1, len(state.owned_by(pid)))),
                )
                try:
                    r = apply_action(board, state, Action(type=ActionType.EXECUTE_TRADE, player=pid, trade=offer), dice)
                    state = r.state
                    record(r.events)
                except InvalidAction:
                    pass
        options = [o for o in allowed_actions(board, state, pid) if o not in ("resign", "build_group")] or ["resign"]
        choice = rng.choice(options)
        group = choice == "build" and rng.random() < 0.5  # the whole group: another way to build
        if rng.random() < 0.04:
            choice = "timeout"
        if rng.random() < 0.002:
            choice = "resign"
        square = None
        if choice in ("build", "sell_building", "mortgage", "unmortgage"):
            owned = state.owned_by(pid)
            if not owned:
                continue
            square = rng.choice(owned)
        try:
            pick = rng.randint(0, 2) if choice == "pick_streetlight" else None
            r = apply_action(board, state, Action(type=ActionType("build_group" if group and square else choice), player=pid, square=square, choice=pick), dice)
        except InvalidAction:
            continue
        state = r.state
        record(r.events)


def streetlights(board, keep: dict[str, list]) -> None:
    """«Noche de farolas» needs someone broke beyond selling everything, which random bots
    rarely are: force it, once per streetlight (FixedDice does not shuffle: 0, 1, 2 are the
    generous client, the fair one and the beating)."""
    for choice in range(3):
        dice = FixedDice([(1, 3)])
        state = new_game(board, ["p0", "p1"], Rules(streetlights=True), dice).state
        state.players[0].cash = 10  # and the 200 ptas tax at square 4
        offered = apply_action(board, state, Action(type=ActionType.ROLL, player="p0"), dice)
        picked = apply_action(board, offered.state, Action(type=ActionType.PICK_STREETLIGHT, player="p0", choice=choice), dice)
        for ev in [*offered.events, *picked.events]:
            bucket = keep.setdefault(variant(ev), [])
            if len(bucket) < PER_VARIANT:
                bucket.append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})
    # and by choice (streetlights_anytime), with no debt: the fair client pays the salary, the beating
    # leaves you at 0 and, rarely, robbed (FixedDice puts the robbery first, _NoRobbery the plain beating)
    for choice, dice_cls in ((0, FixedDice), (1, FixedDice), (2, FixedDice), (2, _NoRobbery)):
        dice = dice_cls([(1, 3)])
        state = new_game(board, ["p0", "p1"], Rules(streetlights=True, streetlights_anytime=True), dice).state
        state.properties["s01"].owner = "p0"
        went = apply_action(board, state, Action(type=ActionType.GO_STREETLIGHTS, player="p0"), dice)
        picked = apply_action(board, went.state, Action(type=ActionType.PICK_STREETLIGHT, player="p0", choice=choice), dice)
        for ev in [*went.events, *picked.events]:
            bucket = keep.setdefault(variant(ev), [])
            if len(bucket) < PER_VARIANT:
                bucket.append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})


def whole_groups(board, keep: dict[str, list]) -> None:
    """A whole group built at once: random bots rarely get to the churches or leave a group uneven."""
    group = next(g for g in board.groups if len(board.group_streets(g.id)) == 3)
    streets = [s.id for s in board.group_streets(group.id)]
    for levels in ((0, 0, 0), (2, 1, 1), (4, 4, 4), (5, 4, 4)):
        dice = FixedDice([])
        state = new_game(board, ["p0", "p1"], Rules(), dice).state
        for sid, level in zip(streets, levels, strict=True):
            state.properties[sid].owner, state.properties[sid].level = "p0", level
        for ev in apply_action(board, state, Action(type=ActionType.BUILD_GROUP, player="p0", square=streets[0]), dice).events:
            keep.setdefault(variant(ev), []).append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})


class _NoRobbery(FixedDice):
    def shuffle(self, items):
        return sorted(items) if "robbed" in items else list(items)


class _SilentHeaven(FixedDice):
    def shuffle(self, items):
        return sorted(items) if "yes" in items else list(items)


def divine_pardon(board, keep: dict[str, list], idol: str | None = None) -> None:
    """«Perdón divino» needs the same kind of ruin as the streetlights: force it, with a prayer
    God hears, one he does not, and one that is declined; and the first two again with only two left,
    when he answers at once."""
    for heard, declined, two in ((True, False, False), (False, False, False), (True, True, False),
                                 (True, False, True), (False, False, True)):
        dice = FixedDice([(1, 3)]) if heard else _SilentHeaven([(1, 3)])
        state = new_game(board, ["p0", "p1"] if two else ["p0", "p1", "p2"],
                         Rules(divine_pardon=True, prayer_at_once_for_two=True), dice).state
        state.players[0].cash = 10  # and the 200 ptas tax at square 4
        offered = apply_action(board, state, Action(type=ActionType.ROLL, player="p0"), dice)
        events = list(offered.events)
        if declined:
            events += apply_action(board, offered.state, Action(type=ActionType.DECLINE_PRAYER, player="p0"), dice).events
        else:
            prayed = apply_action(board, offered.state, Action(type=ActionType.PRAY, player="p0",
                                                                answers=["good", "bad", "good"], idol=idol), dice)
            events += prayed.events
            if not two:
                events += apply_action(board, prayed.state, Action(type=ActionType.RESOLVE_PRAYER, player=SYSTEM_PLAYER), dice).events
        for ev in events:
            bucket = keep.setdefault(variant(ev), [])
            if len(bucket) < PER_VARIANT:
                bucket.append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})


class _Meets(FixedDice):
    """Runs into them on the way out of jail, with this tip, and with a drink or without."""

    def __init__(self, tip: int, drink: bool) -> None:
        super().__init__([(1, 2)])
        self.tip, self.drink = str(tip), drink

    def shuffle(self, items):
        if "met" in items or "drink" in items:
            return ["met" if "met" in items else "drink" if self.drink else "no"]
        return [self.tip] if self.tip in items else list(items)


def encounters(board, keep: dict[str, list]) -> None:
    """Leaving jail on a board with somebody to run into (one time in ten): every tip, with and without
    the drink, and the half rent it pays."""
    for tip in board.encounter.tips:
        for drink in (True, False):
            dice = _Meets(tip.amount, drink)
            state = new_game(board, ["p0", "p1"], Rules(), dice).state
            state.players[0].position, state.players[0].in_jail, state.phase = board.jail_index, True, Phase.IN_JAIL
            for sid in ("u01", "s07"):
                state.properties[sid].owner = "p1"
            out = apply_action(board, state, Action(type=ActionType.PAY_JAIL_FINE, player="p0"), dice)
            moved = apply_action(board, out.state, Action(type=ActionType.ROLL, player="p0"), dice)
            for ev in [*out.events, *moved.events]:
                if ev.kind in ("jail_encounter", "drink_used"):
                    keep.setdefault(variant(ev), []).append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})


def ended_early(board, keep: dict[str, list]) -> None:
    """Games that end from outside the rules: by the administration, or with only bots left."""
    for reason in ("ended_by_admin", "only_bots"):
        dice = FixedDice([])
        state = new_game(board, ["p0", "p1"], Rules(), dice).state
        for ev in apply_action(board, state, Action(type=ActionType.END_GAME, player=SYSTEM_PLAYER, reason=reason), dice).events:
            keep.setdefault(variant(ev), []).append({"kind": ev.kind, "player": ev.player, "data": ev.data, "board": board.id})


def main() -> None:
    keep: dict[str, list] = {}
    for board_id in ("default", "usc"):  # each with its own words
        whole_groups(load_board(CONFIG, board_id), keep)
    for board_id in list_boards(CONFIG):
        board = load_board(CONFIG, board_id)
        for seed in range(120):
            play(board, seed, keep)
    streetlights(load_board(CONFIG, "default"), keep)
    divine_pardon(load_board(CONFIG, "default"), keep)
    for idol in IDOLS["boyberry"]:
        divine_pardon(load_board(CONFIG, "boyberry"), keep, idol)
    encounters(load_board(CONFIG, "boyberry"), keep)
    ended_early(load_board(CONFIG, "default"), keep)
    events = [e for v in sorted(keep) for e in keep[v]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(events, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(events)} events, {len(keep)} variants -> {OUT.relative_to(ROOT)}")
    print(" ".join(sorted(keep)))


if __name__ == "__main__":
    main()
