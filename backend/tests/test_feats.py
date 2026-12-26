"""The facts behind the achievements: the money and the properties worked out from the events are the
ones the engine has, through whole games on every board and with every rule."""

import random
from datetime import datetime, timedelta

import pytest

from ptaspoly_api.services.feats import Ev, fold, new_facts
from ptaspoly_engine import (
    SYSTEM_PLAYER,
    Action,
    ActionType,
    Bid,
    InvalidAction,
    Rules,
    SeededDice,
    TradeOffer,
    allowed_actions,
    apply_action,
    list_boards,
    load_board,
    new_game,
)
from ptaspoly_engine.state import Phase

from .engine.conftest import CONFIG_DIR


def _random_step(board, state, rng):
    """Anything a table might do, on its turn or off it."""
    pid = state.current_player.id
    if state.prayer is not None and state.prayer.status == "praying" and rng.random() < 0.3:
        return Action(type=ActionType.RESOLVE_PRAYER, player=SYSTEM_PLAYER)
    if state.auctions and rng.random() < 0.4:
        bids = [Bid(player=p.id, amount=rng.randint(10, 160), order=i)
                for i, p in enumerate(state.active_players()) if rng.random() < 0.8]
        return Action(type=ActionType.RESOLVE_AUCTION, player=SYSTEM_PLAYER, auction=next(iter(state.auctions)), bids=bids)
    if rng.random() < 0.05:
        a, b = rng.sample([p.id for p in state.players], 2)
        offer = TradeOffer(from_player=a, to_player=b, give_cash=rng.choice([0, 50]), receive_cash=0,
                           give_squares=rng.sample(state.owned_by(a), min(1, len(state.owned_by(a)))),
                           receive_squares=rng.sample(state.owned_by(b), min(rng.randint(0, 2), len(state.owned_by(b)))))
        return Action(type=ActionType.EXECUTE_TRADE, player=b, trade=offer)
    options = [o for o in allowed_actions(board, state, pid) if o != "resign"]
    kind = ActionType(rng.choice(options)) if options and rng.random() > 0.03 else ActionType.TIMEOUT
    owned = state.owned_by(pid)
    square = rng.choice(owned) if owned else None
    return Action(type=kind, player=pid, square=square, choice=rng.randint(0, 2), answers=["good", "bad", "good"])


@pytest.mark.parametrize("board_id", list_boards(CONFIG_DIR))
@pytest.mark.parametrize("seed", range(12))
def test_the_accounts_square_with_the_engine(board_id, seed):
    board = load_board(CONFIG_DIR, board_id)
    snapshot = board.model_dump(mode="json")
    rng, dice = random.Random(seed), SeededDice(seed)
    rules = Rules(max_rounds=80, streetlights=seed % 2 == 0, streetlights_anytime=seed % 4 == 0,
                  divine_pardon=seed % 3 == 0, limited_buildings=seed % 5 == 0, manual_debts=seed % 7 != 0)
    result = new_game(board, ["a", "b", "c", "d"], rules, dice)
    state, now = result.state, datetime(2026, 5, 1)
    facts = new_facts({"rules": rules.model_dump()})

    told = []

    def tell(events, auto):
        told.extend((e.kind, e.player, e.data) for e in events)
        fold(facts, snapshot, [Ev(e.kind, {"player": e.player, **e.data}, auto, now) for e in events], {})

    tell(result.events, False)
    for _ in range(6000):
        if state.finished:
            break
        action = _random_step(board, state, rng)
        try:
            result = apply_action(board, state, action, dice)
        except InvalidAction:
            continue
        state, now = result.state, now + timedelta(seconds=rng.randint(1, 900))
        tell(result.events, action.type == ActionType.TIMEOUT)
        assert {p.id: p.cash for p in state.players} == {k: s["cash"] for k, s in facts["seats"].items()}, result.events
        assert {p.id: p.position for p in state.players} == {k: s.get("pos", 0) for k, s in facts["seats"].items()}
        mine = {k: tuple(v) for k, v in facts["sq"].items() if v[0]}
        assert mine == {k: (v.owner, v.level, v.mortgaged) for k, v in state.properties.items() if v.owner}, result.events
    assert state.phase == Phase.FINISHED
    assert facts["worth"] and facts["end"]
    # what «Todos tus números» tells, counted again by hand from the same events (v3)
    for pid in "abcd":
        mine = [(kind, data) for kind, who, data in told if who == pid]
        rolls = [data["dice"] for kind, data in mine if kind == "dice_rolled"]
        paid = [data for kind, data in mine if kind == "paid"]
        by_hand = {
            "rolls": len(rolls), "rolled_doubles": sum(a == b for a, b in rolls),
            "jailed": sum(kind == "went_to_jail" for kind, _ in mine),
            "jail_doubles": sum(kind == "left_jail" and d["method"] == "doubles" for kind, d in mine),
            "cards": sum(kind == "card_drawn" for kind, _ in mine),
            "salary": sum(d["amount"] for kind, d in mine if kind == "passed_go"),
            "taxes": sum(d["amount"] for d in paid if d["reason"] == "tax"),
            "rent_paid": sum(d["amount"] for d in paid if d["reason"] == "rent"),
            "rent": sum(d["amount"] for kind, _, d in told if kind == "paid" and d["reason"] == "rent" and d["to"] == pid),
            "buys": sum(kind in ("bought", "auction_won") for kind, _ in mine),
            "mortgages": sum(kind == "mortgaged" for kind, _ in mine),
            "trades": sum(kind == "trade_executed" and pid in (who, d["to"]) for kind, who, d in told),
            **{f"sum:{n}": sum(a + b == n for a, b in rolls) for n in range(2, 13)},
        }
        assert {k: facts["seats"][pid]["n"].get(k, 0) for k in by_hand} == by_hand, pid
