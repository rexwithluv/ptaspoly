"""The rules engine.

Single entry point: :func:`apply_action`. It never mutates its input; it returns a
new :class:`GameState` plus the list of :class:`Event` objects describing what
happened. Everything that would require another player to decide something is
resolved automatically, so the game only ever waits for the active player.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from . import building, trades
from .actions import SQUARE_ACTIONS, SYSTEM_PLAYER, Action, ActionType, Event, InvalidAction
from .board import (
    Board,
    Card,
    Collect,
    CollectEach,
    GetOutCard,
    GoToJail,
    MoveBy,
    MoveTo,
    MoveToNearest,
    Pay,
    PayEach,
    Repairs,
    SquareType,
)
from .dice import Dice
from .rent import compute_rent, net_worth
from .state import (
    HOTEL_LEVEL,
    AuctionState,
    DebtState,
    DeckState,
    GameState,
    Phase,
    PlayerState,
    PrayerState,
    PropertyState,
    Rules,
)

MAX_TIMEOUT_STEPS = 50


@dataclass
class ActionResult:
    state: GameState
    events: list[Event]


@dataclass
class _Ctx:
    board: Board
    state: GameState
    dice: Dice
    events: list[Event] = field(default_factory=list)

    def emit(self, kind: str, player: str | None = None, **data) -> None:
        self.events.append(Event(kind=kind, player=player, data=data))


# --------------------------------------------------------------------------
# Game creation
# --------------------------------------------------------------------------


def new_game(board: Board, player_ids: list[str], rules: Rules, dice: Dice) -> ActionResult:
    if not 2 <= len(player_ids) <= 8:
        raise InvalidAction("bad_player_count")
    if len(set(player_ids)) != len(player_ids):
        raise InvalidAction("duplicate_players")
    order = dice.shuffle(player_ids)
    state = GameState(
        rules=rules,
        players=[PlayerState(id=pid, cash=rules.starting_cash) for pid in order],
        properties={s.id: PropertyState() for s in board.ownable_squares()},
        decks={
            deck_id: DeckState(order=dice.shuffle([c.id for c in deck.cards]))
            for deck_id, deck in board.decks.items()
        },
        houses_left=rules.house_supply,
        hotels_left=rules.hotel_supply,
    )
    ctx = _Ctx(board, state, dice)
    ctx.emit("game_started", order=order)
    ctx.emit("turn_started", state.current_player.id, turn=state.turn_number, round=state.round)
    return ActionResult(state, ctx.events)


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


def apply_action(board: Board, state: GameState, action: Action, dice: Dice) -> ActionResult:
    if state.finished:
        raise InvalidAction("game_finished")
    ctx = _Ctx(board, state.model_copy(deep=True), dice)
    s = ctx.state

    if action.type == ActionType.RESIGN:
        player = _find_player(s, action.player)
        if player.bankrupt:
            raise InvalidAction("already_out")
        _resign(ctx, player)
    elif action.type == ActionType.EXECUTE_TRADE:
        _execute_trade(ctx, action)
    elif action.type == ActionType.RESOLVE_AUCTION:
        _resolve_auction(ctx, action)
    elif action.type == ActionType.RESOLVE_PRAYER:
        if action.player != SYSTEM_PLAYER:
            raise InvalidAction("not_allowed")
        _resolve_prayer(ctx)
    elif action.type == ActionType.END_GAME:
        if action.player != SYSTEM_PLAYER:
            raise InvalidAction("not_allowed")
        _end_game(ctx, action.reason)
    elif action.type in SQUARE_ACTIONS and s.current_player.id != action.player:
        # off-turn management (classic rule: you may build or mortgage between turns)
        if not s.rules.off_turn_management:
            raise InvalidAction("not_your_turn")
        _HANDLERS[action.type](ctx, action)
    else:
        if s.current_player.id != action.player:
            raise InvalidAction("not_your_turn")
        handler = _HANDLERS.get(action.type)
        if handler is None:
            raise InvalidAction("unknown_action")
        handler(ctx, action)

    _settle(ctx)
    _answer_at_once(ctx)
    return ActionResult(ctx.state, ctx.events)


def allowed_actions(board: Board, state: GameState, player_id: str) -> list[str]:
    """Which action types make sense right now for ``player_id`` (used by clients)."""
    if state.finished:
        return []
    try:
        player = state.player(player_id)
    except KeyError:
        return []
    if player.bankrupt:
        return []
    if state.current_player.id != player_id:
        off_turn = [a.value for a in SQUARE_ACTIONS] if state.rules.off_turn_management else []
        return [*off_turn, ActionType.RESIGN.value]
    phase = state.phase
    result: list[str] = []
    if phase == Phase.STREETLIGHTS:
        return [ActionType.PICK_STREETLIGHT.value]
    if phase == Phase.PRAYER:
        return [ActionType.PRAY.value, ActionType.DECLINE_PRAYER.value]
    if phase == Phase.RAISING_FUNDS:
        assert state.debt is not None
        if player.cash >= state.debt.amount:
            result.append(ActionType.PAY_DEBT.value)
        return [*result, ActionType.AUTO_LIQUIDATE.value, ActionType.SELL_BUILDING.value,
                ActionType.MORTGAGE.value, ActionType.RESIGN.value]
    if phase in (Phase.AWAITING_ROLL, Phase.IN_JAIL):
        result.append(ActionType.ROLL.value)
    if phase == Phase.IN_JAIL:
        if player.cash >= state.rules.jail_fine:
            result.append(ActionType.PAY_JAIL_FINE.value)
        if player.jail_cards:
            result.append(ActionType.USE_JAIL_CARD.value)
    if phase == Phase.AWAITING_BUY:
        result += [ActionType.BUY.value, ActionType.DECLINE.value]
    if phase == Phase.MANAGE:
        result.append(ActionType.END_TURN.value)
    if _can_go_streetlights(state, player):
        result.append(ActionType.GO_STREETLIGHTS.value)
    if phase in _MANAGEMENT_PHASES:
        result += [a.value for a in SQUARE_ACTIONS]
    result.append(ActionType.RESIGN.value)
    return result


# --------------------------------------------------------------------------
# Handlers
# --------------------------------------------------------------------------

_MANAGEMENT_PHASES = {Phase.AWAITING_ROLL, Phase.IN_JAIL, Phase.AWAITING_BUY, Phase.MANAGE}
# while raising funds you may only sell or mortgage
_RAISING_ACTIONS = {ActionType.SELL_BUILDING, ActionType.MORTGAGE}


def _manager(ctx: _Ctx, action: Action) -> PlayerState:
    """The player managing their properties: the active one (in the right phase) or anyone off-turn."""
    s = ctx.state
    actor = _find_player(s, action.player)
    if actor.bankrupt:
        raise InvalidAction("already_out")
    if actor.id == s.current_player.id:
        if s.phase == Phase.RAISING_FUNDS:
            if action.type not in _RAISING_ACTIONS:
                raise InvalidAction("wrong_phase", phase=s.phase.value)
        else:
            _require_phase(s, *_MANAGEMENT_PHASES)
    return actor


def _require_phase(state: GameState, *phases: Phase) -> None:
    if state.phase not in phases:
        raise InvalidAction("wrong_phase", phase=state.phase.value)


def _roll(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.AWAITING_ROLL, Phase.IN_JAIL)
    player = s.current_player
    d1, d2 = ctx.dice.roll()
    s.last_roll = (d1, d2)
    doubles = d1 == d2
    ctx.emit("dice_rolled", player.id, dice=[d1, d2], doubles=doubles)
    total = d1 + d2

    if s.phase == Phase.IN_JAIL:
        s.extra_roll = False
        if doubles:
            _release(ctx, player, "doubles")
        else:
            player.jail_attempts += 1
            if player.jail_attempts < s.rules.max_jail_attempts:
                ctx.emit("stayed_in_jail", player.id, attempt=player.jail_attempts)
                s.phase = Phase.MANAGE
                return
            if not _pay(ctx, player, s.rules.jail_fine, None, "jail_fine"):
                return
            _release(ctx, player, "forced_fine")
        _move_by(ctx, player, total)
        _land(ctx, player, total)
        _after_move(ctx)
        return

    if doubles:
        s.doubles_count += 1
        if s.doubles_count >= 3:
            _send_to_jail(ctx, player, "three_doubles")
            s.phase = Phase.MANAGE
            return
    s.extra_roll = doubles
    _move_by(ctx, player, total)
    _land(ctx, player, total)
    _after_move(ctx)


def _buy(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.AWAITING_BUY)
    player = s.current_player
    assert s.pending_buy
    square = ctx.board.square(s.pending_buy)
    price = square.price or 0
    if player.cash < price:
        raise InvalidAction("insufficient_funds", amount=price)
    player.cash -= price
    s.properties[square.id].owner = player.id
    ctx.emit("bought", player.id, square=square.id, price=price)
    s.pending_buy = None
    s.phase = Phase.AWAITING_ROLL if s.extra_roll else Phase.MANAGE


def _decline(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.AWAITING_BUY)
    square = s.pending_buy
    ctx.emit("declined", s.current_player.id, square=square)
    s.pending_buy = None
    s.phase = Phase.AWAITING_ROLL if s.extra_roll else Phase.MANAGE
    if square:
        _open_auction(ctx, square, s.current_player.id)


def _build(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    player = _manager(ctx, action)
    cost = building.check_build(ctx.board, s, player.id, action.square)
    assert action.square
    player.cash -= cost
    building.apply_build(s, action.square)
    ctx.emit("built", player.id, square=action.square, level=s.properties[action.square].level, cost=cost)


def _build_group(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    player = _manager(ctx, action)
    step = building.check_build_group(ctx.board, s, player.id, action.square)
    player.cash -= step.cost
    for sid in step.squares:
        building.apply_build(s, sid)
    ctx.emit(
        "group_built", player.id, group=ctx.board.square(step.squares[0]).group, squares=step.squares,
        level=step.level, cost=step.cost,
    )


def _sell_building(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    player = _manager(ctx, action)
    refund = building.check_sell(ctx.board, s, player.id, action.square)
    assert action.square
    building.apply_sell(s, action.square)
    player.cash += refund
    ctx.emit(
        "building_sold", player.id, square=action.square, level=s.properties[action.square].level,
        refund=refund, forced=False,
    )


def _mortgage(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    player = _manager(ctx, action)
    value = building.check_mortgage(ctx.board, s, player.id, action.square)
    assert action.square
    s.properties[action.square].mortgaged = True
    player.cash += value
    ctx.emit("mortgaged", player.id, square=action.square, amount=value, forced=False)


def _unmortgage(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    player = _manager(ctx, action)
    cost = building.check_unmortgage(ctx.board, s, player.id, action.square)
    assert action.square
    s.properties[action.square].mortgaged = False
    player.cash -= cost
    ctx.emit("unmortgaged", player.id, square=action.square, amount=cost)


def _pay_jail_fine(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.IN_JAIL)
    player = s.current_player
    if player.cash < s.rules.jail_fine:
        raise InvalidAction("insufficient_funds", amount=s.rules.jail_fine)
    player.cash -= s.rules.jail_fine
    ctx.emit("paid", player.id, amount=s.rules.jail_fine, to=None, reason="jail_fine")
    _release(ctx, player, "fine")
    s.phase = Phase.AWAITING_ROLL


def _use_jail_card(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.IN_JAIL)
    player = s.current_player
    if not player.jail_cards:
        raise InvalidAction("no_jail_card")
    card = player.jail_cards.pop(0)
    _release(ctx, player, "card", card=card)
    s.phase = Phase.AWAITING_ROLL


def _end_turn(ctx: _Ctx, action: Action) -> None:
    _require_phase(ctx.state, Phase.MANAGE)
    _advance_turn(ctx)


def _timeout(ctx: _Ctx, action: Action) -> None:
    """Play the safest default actions until the turn passes to someone else."""
    s = ctx.state
    starting_turn = s.turn_number
    ctx.emit("turn_timed_out", s.current_player.id)
    for _ in range(MAX_TIMEOUT_STEPS):
        if s.finished or s.turn_number != starting_turn:
            return
        step = prudent_action(s, ctx.dice)
        _HANDLERS[step.type](ctx, step)
        _settle(ctx)
    raise AssertionError("timeout did not finish the turn")  # pragma: no cover


def prudent_action(state: GameState, dice: Dice) -> Action:
    """The safest next step for the active player: what «play for me» does, and what the bots do
    (ptaspoly_engine.bots) except when they choose to buy. Roll, never buy, end the turn, let the
    bank pay a debt, a streetlight at random, no prayer."""
    player = state.current_player
    phase = state.phase
    if phase in (Phase.AWAITING_ROLL, Phase.IN_JAIL):
        return Action(type=ActionType.ROLL, player=player.id)
    if phase == Phase.AWAITING_BUY:
        return Action(type=ActionType.DECLINE, player=player.id)
    if phase == Phase.RAISING_FUNDS:
        return Action(type=ActionType.AUTO_LIQUIDATE, player=player.id)
    if phase == Phase.STREETLIGHTS:
        choice = int(dice.shuffle(["0", "1", "2"])[0])
        return Action(type=ActionType.PICK_STREETLIGHT, player=player.id, choice=choice)
    if phase == Phase.PRAYER:
        return Action(type=ActionType.DECLINE_PRAYER, player=player.id)
    return Action(type=ActionType.END_TURN, player=player.id)


_HANDLERS: dict[ActionType, Callable[[_Ctx, Action], None]] = {
    ActionType.ROLL: _roll,
    ActionType.BUY: _buy,
    ActionType.DECLINE: _decline,
    ActionType.BUILD: _build,
    ActionType.BUILD_GROUP: _build_group,
    ActionType.SELL_BUILDING: _sell_building,
    ActionType.MORTGAGE: _mortgage,
    ActionType.UNMORTGAGE: _unmortgage,
    ActionType.PAY_JAIL_FINE: _pay_jail_fine,
    ActionType.USE_JAIL_CARD: _use_jail_card,
    ActionType.END_TURN: _end_turn,
    ActionType.TIMEOUT: _timeout,
    ActionType.PAY_DEBT: lambda ctx, action: _pay_debt(ctx, action),
    ActionType.AUTO_LIQUIDATE: lambda ctx, action: _auto_liquidate(ctx, action),
    ActionType.PICK_STREETLIGHT: lambda ctx, action: _pick_streetlight(ctx, action),
    ActionType.GO_STREETLIGHTS: lambda ctx, action: _go_streetlights(ctx, action),
    ActionType.PRAY: lambda ctx, action: _pray(ctx, action),
    ActionType.DECLINE_PRAYER: lambda ctx, action: _decline_prayer(ctx, action),
}


# --------------------------------------------------------------------------
# Movement and landing
# --------------------------------------------------------------------------


def _collect_salary(ctx: _Ctx, player: PlayerState) -> None:
    amount = ctx.state.rules.salary
    if amount:
        player.cash += amount
        ctx.emit("passed_go", player.id, amount=amount)


def _move_by(ctx: _Ctx, player: PlayerState, steps: int) -> None:
    size = ctx.board.size
    old = player.position
    raw = old + steps
    player.position = raw % size
    ctx.emit("moved", player.id, **{"from": old, "to": player.position, "steps": steps})
    if steps > 0 and raw >= size:
        _collect_salary(ctx, player)


def _move_to(ctx: _Ctx, player: PlayerState, target: int, collect_salary: bool = True) -> None:
    old = player.position
    player.position = target
    ctx.emit("moved", player.id, **{"from": old, "to": target, "steps": None})
    if collect_salary and target < old:
        _collect_salary(ctx, player)


def _land(
    ctx: _Ctx,
    player: PlayerState,
    dice_total: int,
    rent_multiplier: int = 1,
    dice_multiplier: int | None = None,
) -> None:
    s = ctx.state
    square = ctx.board.squares[player.position]
    t = square.type
    if t == SquareType.GO_TO_JAIL:
        _send_to_jail(ctx, player, "square")
    elif t == SquareType.TAX:
        _charge(ctx, player, square.amount or 0, None, "tax", square=square.id)
    elif t in (SquareType.CHANCE, SquareType.COMMUNITY):
        _draw_card(ctx, player, t.value, dice_total)
    elif square.ownable:
        prop = s.properties[square.id]
        if prop.owner is None and square.id in s.auctioned_squares():
            ctx.emit("square_in_auction", player.id, square=square.id)
        elif prop.owner is None:
            if player.cash >= (square.price or 0):
                s.pending_buy = square.id
                ctx.emit("can_buy", player.id, square=square.id, price=square.price)
            else:
                ctx.emit("cannot_afford", player.id, square=square.id, price=square.price)
                _open_auction(ctx, square.id, player.id)
        elif prop.owner == player.id:
            pass
        elif prop.mortgaged:
            ctx.emit("rent_waived", player.id, square=square.id, reason="mortgaged")
        else:
            rent = compute_rent(ctx.board, s, square, dice_total, rent_multiplier, dice_multiplier)
            if rent > 0:
                rent = _with_a_drink(ctx, player, rent, square.id)
                _charge(ctx, player, rent, prop.owner, "rent", square=square.id)


def _after_move(ctx: _Ctx) -> None:
    s = ctx.state
    player = s.current_player
    if player.bankrupt or s.finished or s.debt is not None:
        return
    if s.prayer is not None and s.prayer.player == player.id and s.prayer.status == "unanswered":
        # the debt of an unanswered prayer was charged before rolling: now the turn starts
        s.prayer = None
        s.phase = Phase.IN_JAIL if player.in_jail else Phase.AWAITING_ROLL
        return
    if player.in_jail:
        s.extra_roll = False
        s.pending_buy = None
        s.phase = Phase.MANAGE
    elif s.pending_buy:
        s.phase = Phase.AWAITING_BUY
    elif s.extra_roll:
        s.phase = Phase.AWAITING_ROLL
    else:
        s.phase = Phase.MANAGE


def _send_to_jail(ctx: _Ctx, player: PlayerState, reason: str) -> None:
    s = ctx.state
    player.position = ctx.board.jail_index
    player.in_jail = True
    player.jail_attempts = 0
    s.doubles_count = 0
    s.extra_roll = False
    s.pending_buy = None
    ctx.emit("went_to_jail", player.id, reason=reason)


def _release(ctx: _Ctx, player: PlayerState, method: str, **extra) -> None:
    player.in_jail = False
    player.jail_attempts = 0
    ctx.emit("left_jail", player.id, method=method, **extra)
    _maybe_encounter(ctx, player)


def _one_in(ctx: _Ctx, n: int, what: str) -> bool:
    return ctx.dice.shuffle(["no"] * (n - 1) + [what])[0] == what


def _maybe_encounter(ctx: _Ctx, player: PlayerState) -> None:
    """On some boards you may run into somebody on your way out: a tip, and maybe a drink in hand."""
    e = ctx.board.encounter
    if e is None or not _one_in(ctx, e.one_in, "met"):
        return
    tip = int(ctx.dice.shuffle([str(t.amount) for t in e.tips for _ in range(t.weight)])[0])
    # one drink at a time: with one in hand there is no second
    drink = player.id not in ctx.state.drinks and _one_in(ctx, e.drink_one_in, "drink")
    player.cash += tip
    if drink:
        ctx.state.drinks.append(player.id)
    ctx.emit("jail_encounter", player.id, tip=tip, drink=drink)


def _with_a_drink(ctx: _Ctx, player: PlayerState, rent: int, square: str) -> int:
    """The rent, or half of it (rounded down) for whoever has a drink in hand; the drink is gone."""
    if player.id not in ctx.state.drinks:
        return rent
    ctx.state.drinks.remove(player.id)
    half = rent // 2
    ctx.emit("drink_used", player.id, square=square, rent=rent, saved=rent - half)
    return half


# --------------------------------------------------------------------------
# Cards
# --------------------------------------------------------------------------


def _draw_card(ctx: _Ctx, player: PlayerState, deck_id: str, dice_total: int) -> None:
    s = ctx.state
    deck_state = s.decks[deck_id]
    held = {cid for p in s.players for cid in p.jail_cards}
    card_id = None
    for _ in range(len(deck_state.order)):
        candidate = deck_state.order[deck_state.position]
        deck_state.position = (deck_state.position + 1) % len(deck_state.order)
        if candidate not in held:
            card_id = candidate
            break
    if card_id is None:  # every card is held as a get-out card; extremely unlikely
        return
    card: Card = next(c for c in ctx.board.decks[deck_id].cards if c.id == card_id)
    ctx.emit("card_drawn", player.id, deck=deck_id, card=card.id)
    _apply_card(ctx, player, card, dice_total)


def _apply_card(ctx: _Ctx, player: PlayerState, card: Card, dice_total: int) -> None:
    s = ctx.state
    e = card.effect
    if isinstance(e, MoveTo):
        _move_to(ctx, player, ctx.board.index_of(e.target), e.collect_salary)
        _land(ctx, player, dice_total)
    elif isinstance(e, MoveBy):
        if e.steps >= 0:
            _move_by(ctx, player, e.steps)
        else:
            _move_to(ctx, player, (player.position + e.steps) % ctx.board.size, collect_salary=False)
        _land(ctx, player, dice_total)
    elif isinstance(e, MoveToNearest):
        size = ctx.board.size
        for step in range(1, size + 1):
            idx = (player.position + step) % size
            if ctx.board.squares[idx].type.value == e.square_type:
                _move_by(ctx, player, step)
                _land(ctx, player, dice_total, e.rent_multiplier, e.dice_multiplier)
                break
    elif isinstance(e, Collect):
        player.cash += e.amount
        ctx.emit("collected", player.id, amount=e.amount, **{"from": None}, reason="card")
    elif isinstance(e, Pay):
        _charge(ctx, player, e.amount, None, "card")
    elif isinstance(e, PayEach):
        for other in [p for p in s.players if p.id != player.id and not p.bankrupt]:
            if not _pay(ctx, player, e.amount, other.id, "card"):
                break
    elif isinstance(e, CollectEach):
        for other in [p for p in s.players if p.id != player.id and not p.bankrupt]:
            _pay(ctx, other, e.amount, player.id, "card")
    elif isinstance(e, GoToJail):
        _send_to_jail(ctx, player, "card")
    elif isinstance(e, GetOutCard):
        player.jail_cards.append(card.id)
    elif isinstance(e, Repairs):
        houses = hotels = 0
        for sid in s.owned_by(player.id):
            level = s.properties[sid].level
            if level == HOTEL_LEVEL:
                hotels += 1
            else:
                houses += level
        amount = houses * e.per_house + hotels * e.per_hotel
        # the bill, even when it is 0: otherwise "you pay nothing" is only a silence (#160)
        ctx.emit(
            "repairs", player.id,
            houses=houses, hotels=hotels, per_house=e.per_house, per_hotel=e.per_hotel, amount=amount,
        )
        if amount:
            _charge(ctx, player, amount, None, "repairs")


# --------------------------------------------------------------------------
# Money, liquidation and bankruptcy
# --------------------------------------------------------------------------


def _pay(
    ctx: _Ctx,
    payer: PlayerState,
    amount: int,
    creditor: str | None,
    reason: str,
    square: str | None = None,
) -> bool:
    """Charge ``payer``. Raises funds automatically; declares bankruptcy if impossible.

    Returns True if the debt was paid in full.
    """
    if payer.bankrupt or amount <= 0:
        return not payer.bankrupt
    if payer.cash < amount:
        _raise_funds(ctx, payer, amount)
    if payer.cash >= amount:
        payer.cash -= amount
        if creditor:
            ctx.state.player(creditor).cash += amount
        ctx.emit("paid", payer.id, amount=amount, to=creditor, reason=reason, square=square)
        return True
    # what was owed and what everything sold and mortgaged came to: clients explain the bankruptcy
    _declare_bankrupt(ctx, payer, creditor, owed=amount, reason=reason, had=payer.cash)
    return False


def _raise_funds(ctx: _Ctx, player: PlayerState, target: int) -> None:
    """Automatic, deterministic liquidation.

    Order chosen to minimise losses: first mortgage unimproved properties (cheapest
    first, no value lost except future interest), then sell buildings one level at a
    time (keeping groups even), mortgaging again as groups become unimproved.
    """
    board, s = ctx.board, ctx.state
    while player.cash < target:
        mortgageable = []
        for sid in s.owned_by(player.id):
            try:
                value = building.check_mortgage(board, s, player.id, sid)
            except InvalidAction:
                continue
            mortgageable.append((value, board.index_of(sid), sid))
        if mortgageable:
            value, _, sid = min(mortgageable)
            s.properties[sid].mortgaged = True
            player.cash += value
            ctx.emit("mortgaged", player.id, square=sid, amount=value, forced=True)
            continue
        sellable = []
        for sid in s.owned_by(player.id):
            prop = s.properties[sid]
            if prop.level > 0:
                sellable.append((-prop.level, board.index_of(sid), sid))
        if not sellable:
            return
        _, _, sid = min(sellable)
        sq = board.square(sid)
        assert sq.group
        cost = board.group(sq.group).build_cost
        try:
            refund = building.check_sell(board, s, player.id, sid)
            building.apply_sell(s, sid)
        except InvalidAction:
            # limited supply and a hotel cannot be broken into houses: sell it entirely
            levels = s.properties[sid].level
            refund = levels * cost // 2
            s.properties[sid].level = 0
            s.hotels_left += 1
        player.cash += refund
        ctx.emit(
            "building_sold", player.id, square=sid, level=s.properties[sid].level, refund=refund, forced=True
        )


def _declare_bankrupt(
    ctx: _Ctx, player: PlayerState, creditor: str | None, **debt: Any
) -> None:
    """``debt`` (owed, reason, had) goes into the event when a payment could not be covered."""
    s = ctx.state
    if s.current_player.id == player.id:
        s.debt = None
    if s.prayer is not None and s.prayer.player == player.id:
        s.prayer = None
    if player.id in s.drinks:
        s.drinks.remove(player.id)
    remaining = player.cash
    player.cash = 0
    player.bankrupt = True
    player.jail_cards.clear()
    player.in_jail = False
    transferred_mortgaged: list[str] = []
    for sid in s.owned_by(player.id):
        prop = s.properties[sid]
        if creditor and prop.mortgaged:
            transferred_mortgaged.append(sid)
        if prop.level:
            # return buildings to the supply
            if prop.level == HOTEL_LEVEL:
                s.hotels_left += 1
            else:
                s.houses_left += prop.level
            prop.level = 0
        if creditor:
            prop.owner = creditor
        else:
            prop.owner = None
            prop.mortgaged = False
    if creditor and remaining:
        s.player(creditor).cash += remaining
    ctx.emit("bankrupt", player.id, creditor=creditor, cash_transferred=remaining if creditor else 0, **debt)
    _check_last_standing(ctx)
    if creditor and transferred_mortgaged and s.rules.mortgaged_transfer_interest and not s.finished:
        fee = sum(trades.mortgage_interest(ctx.board, s, sid) for sid in transferred_mortgaged)
        heir = s.player(creditor)
        if _pay(ctx, heir, fee, None, "mortgage_interest"):
            ctx.emit("mortgage_interest_paid", heir.id, amount=fee, squares=transferred_mortgaged)


def _resign(ctx: _Ctx, player: PlayerState) -> None:
    ctx.emit("resigned", player.id)
    _declare_bankrupt(ctx, player, None)


def _check_last_standing(ctx: _Ctx) -> None:
    s = ctx.state
    active = s.active_players()
    if len(active) <= 1 and not s.finished:
        _finish(ctx, active[0].id if active else None, "last_standing")


def _richest(ctx: _Ctx):
    s = ctx.state
    return max((p for p in s.players if not p.bankrupt), key=lambda p: net_worth(ctx.board, s, p.id))


def _end_game(ctx: _Ctx, reason: str) -> None:
    """Ended from outside the rules (the administration, or only bots left): whoever is richest wins, as with the
    round limit. Not a rule of the game, so it does not depend on the game's rule version."""
    s = ctx.state
    s.debt = None
    s.turn_number += 1
    _finish(ctx, _richest(ctx).id, reason)


def _finish(ctx: _Ctx, winner: str | None, reason: str) -> None:
    s = ctx.state
    s.phase = Phase.FINISHED
    s.winner = winner
    s.pending_buy = None
    worth = {p.id: net_worth(ctx.board, s, p.id) for p in s.players if not p.bankrupt}
    ctx.emit("game_finished", winner, reason=reason, net_worth=worth)


# --------------------------------------------------------------------------
# Turn flow
# --------------------------------------------------------------------------


def _settle(ctx: _Ctx) -> None:
    """Called after every handler: if the active player went bankrupt, pass the turn."""
    s = ctx.state
    if not s.finished and s.current_player.bankrupt:
        _advance_turn(ctx)


def _advance_turn(ctx: _Ctx) -> None:
    s = ctx.state
    n = len(s.players)
    idx = s.current
    praying = s.prayer.player if s.prayer is not None and s.prayer.status == "praying" else None
    for _ in range(n):
        idx = (idx + 1) % n
        if not s.players[idx].bankrupt and s.players[idx].id != praying:
            break
    s.doubles_count = 0
    s.extra_roll = False
    s.pending_buy = None
    s.last_roll = None
    s.debt = None
    if idx <= s.current:
        s.round += 1
        if s.rules.max_rounds and s.round > s.rules.max_rounds:
            richest = _richest(ctx)
            s.turn_number += 1
            _finish(ctx, richest.id, "max_rounds")
            return
    s.current = idx
    s.turn_number += 1
    player = s.current_player
    s.phase = Phase.IN_JAIL if player.in_jail else Phase.AWAITING_ROLL
    ctx.emit("turn_started", player.id, turn=s.turn_number, round=s.round)
    if s.prayer is not None and s.prayer.player == player.id and s.prayer.status == "unanswered":
        _charge_unanswered(ctx, player, s.prayer)


# --------------------------------------------------------------------------
# Debts (manual liquidation by the active player)
# --------------------------------------------------------------------------


def max_raisable(board: Board, state: GameState, player_id: str) -> int:
    """Cash a player could have after selling every building and mortgaging everything."""
    player = state.player(player_id)
    total = player.cash
    for sid in state.owned_by(player_id):
        sq = board.square(sid)
        prop = state.properties[sid]
        if not prop.mortgaged:
            total += sq.mortgage_value
        if prop.level and sq.group:
            total += prop.level * board.group(sq.group).build_cost // 2
    return total


def _charge(
    ctx: _Ctx,
    player: PlayerState,
    amount: int,
    creditor: str | None,
    reason: str,
    square: str | None = None,
    pray: bool = True,
) -> bool:
    """Charge the active player. If they are short but could raise the money, let them choose
    what to sell (phase RAISING_FUNDS) instead of liquidating automatically."""
    s = ctx.state
    if (
        s.rules.manual_debts
        and amount > player.cash
        and player.id == s.current_player.id
        and not s.finished
        and s.debt is None
        and max_raisable(ctx.board, s, player.id) >= amount
    ):
        s.debt = DebtState(amount=amount, creditor=creditor, reason=reason, square=square)
        s.phase = Phase.RAISING_FUNDS
        ctx.emit("debt_pending", player.id, amount=amount, to=creditor, reason=reason, square=square)
        return False
    if (
        pray
        and s.rules.divine_pardon
        and player.id not in s.prayers_used
        and s.prayer is None
        and amount > player.cash
        and player.id == s.current_player.id
        and not s.finished
        and s.debt is None
        and max_raisable(ctx.board, s, player.id) < amount
    ):
        # «Perdón divino»: before going bankrupt, once per game, you may confess and pray
        s.debt = DebtState(amount=amount, creditor=creditor, reason=reason, square=square)
        questions = ctx.dice.shuffle(list(PRAYER_QUESTIONS))[:PRAYER_QUESTION_COUNT]
        s.prayer = PrayerState(player=player.id, debt=s.debt.model_copy(), questions=questions)
        s.phase = Phase.PRAYER
        ctx.emit("prayer_offered", player.id, amount=amount, to=creditor, reason=reason, square=square,
                 questions=questions)
        return False
    if (
        s.rules.streetlights
        and player.id not in s.streetlights_used
        and amount > player.cash
        and player.id == s.current_player.id
        and not s.finished
        and s.debt is None
        and max_raisable(ctx.board, s, player.id) < amount
    ):
        # «Noche de farolas»: instead of going bankrupt, once per game, pick a streetlight
        s.streetlights_used.append(player.id)
        s.debt = DebtState(amount=amount, creditor=creditor, reason=reason, square=square)
        s.phase = Phase.STREETLIGHTS
        ctx.emit("streetlights_offered", player.id, amount=amount, to=creditor, reason=reason,
                 square=square, missing=amount - player.cash)
        return False
    return _pay(ctx, player, amount, creditor, reason, square=square)


def _pay_debt(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.RAISING_FUNDS)
    debt = s.debt
    assert debt is not None
    player = s.current_player
    if player.cash < debt.amount:
        raise InvalidAction("insufficient_funds", amount=debt.amount)
    s.debt = None
    _pay(ctx, player, debt.amount, debt.creditor, debt.reason, square=debt.square)
    _after_move(ctx)


def _auto_liquidate(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.RAISING_FUNDS)
    debt = s.debt
    assert debt is not None
    player = s.current_player
    s.debt = None
    ctx.emit("auto_liquidation", player.id, amount=debt.amount)
    _pay(ctx, player, debt.amount, debt.creditor, debt.reason, square=debt.square)
    _after_move(ctx)


# the three streetlights hide two clients and a beating; which is which is decided when you pick
STREETLIGHT_OUTCOMES = ("generous", "fair", "beaten")
# a generous client's tip, as a draw of 50 with these weights: 500 is the usual one, 2500 a VIP
STREETLIGHT_TIPS = (100,) * 10 + (500,) * 25 + (1000,) * 10 + (1500,) * 4 + (2500,) * 1


# going by choice: a beating can, as rarely as a VIP client, come with a robbery (1 in 50 beatings)
STREETLIGHT_ROBBERY = ("robbed",) + ("beaten",) * 49


def _can_go_streetlights(s: GameState, player: PlayerState) -> bool:
    return (
        s.rules.streetlights
        and s.rules.streetlights_anytime
        and player.id not in s.streetlights_used
        and s.phase in (Phase.AWAITING_ROLL, Phase.MANAGE)
        and s.debt is None
        and not s.finished
        and not player.bankrupt
    )


def _go_streetlights(ctx: _Ctx, action: Action) -> None:
    """A night out by choice, on your own turn: no debt, the same three streetlights."""
    s = ctx.state
    player = s.current_player
    if not (s.rules.streetlights and s.rules.streetlights_anytime):
        raise InvalidAction("rule_disabled")
    if player.id in s.streetlights_used:
        raise InvalidAction("streetlights_used")
    if not _can_go_streetlights(s, player):
        raise InvalidAction("wrong_phase", phase=s.phase.value)
    s.streetlights_used.append(player.id)
    s.streetlights_return = s.phase
    s.phase = Phase.STREETLIGHTS
    ctx.emit("streetlights_visited", player.id)


def _pick_free_streetlight(ctx: _Ctx, player: PlayerState, choice: int, outcome: str) -> None:
    s = ctx.state
    had = player.cash
    if outcome == "beaten":
        outcome = ctx.dice.shuffle(list(STREETLIGHT_ROBBERY))[0]
    if outcome in ("beaten", "robbed"):
        player.cash = 0
        mortgaged: list[str] = []
        if outcome == "robbed":
            # they take everything: the buildings go back to the bank and every street ends up mortgaged
            for sid in s.owned_by(player.id):
                prop = s.properties[sid]
                if prop.level:
                    if prop.level == HOTEL_LEVEL:
                        s.hotels_left += 1
                    else:
                        s.houses_left += prop.level
                    prop.level = 0
                if not prop.mortgaged:
                    prop.mortgaged = True
                    mortgaged.append(sid)
        ctx.emit("streetlights_picked", player.id, choice=choice, outcome=outcome, amount=0, tip=0, free=True,
                 lost=had, mortgaged=mortgaged)
    else:
        tip = int(ctx.dice.shuffle([str(t) for t in STREETLIGHT_TIPS])[0]) if outcome == "generous" else 0
        paid = tip if outcome == "generous" else s.rules.salary
        player.cash += paid
        ctx.emit("streetlights_picked", player.id, choice=choice, outcome=outcome, amount=paid, tip=tip, free=True)
    s.phase = s.streetlights_return or Phase.MANAGE
    s.streetlights_return = None


def _pick_streetlight(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.STREETLIGHTS)
    if action.choice is None:
        raise InvalidAction("choose_streetlight")
    player = s.current_player
    outcome = ctx.dice.shuffle(list(STREETLIGHT_OUTCOMES))[action.choice]
    debt = s.debt
    if debt is None:  # by choice
        _pick_free_streetlight(ctx, player, action.choice, outcome)
        return
    if outcome == "beaten":
        ctx.emit("streetlights_picked", player.id, choice=action.choice, outcome=outcome, amount=0, tip=0)
        s.debt = None
        _declare_bankrupt(ctx, player, debt.creditor, owed=debt.amount, reason=debt.reason, had=player.cash,
                          streetlights=True)
        return
    missing = max(0, debt.amount - player.cash)
    tip = int(ctx.dice.shuffle([str(t) for t in STREETLIGHT_TIPS])[0]) if outcome == "generous" else 0
    player.cash += missing + tip
    ctx.emit("streetlights_picked", player.id, choice=action.choice, outcome=outcome, amount=missing + tip, tip=tip)
    s.debt = None
    _pay(ctx, player, debt.amount, debt.creditor, debt.reason, square=debt.square)
    _after_move(ctx)


# «Perdón divino»: the situations of the confession (texts live in the clients, in every language)
PRAYER_QUESTIONS = ("purse", "wallet", "bus_seat", "exam", "change", "kitten", "lost_child", "neighbour",
                    "tip", "car_scratch", "blood", "lottery")
PRAYER_QUESTION_COUNT = 3
# how likely God is to listen, out of 10, by how many good deeds you chose
PRAYER_CHANCE = (1, 3, 5, 7)
# where it is not God who listens: the idols to choose from, by the board's voice. Only who answers and
# what they say changes, never the odds. A prayer with none (from before choosing existed) was to Lady Gaga
IDOLS = {"boyberry": ("badgyal", "ariana", "gaga")}


def _to(prayer: PrayerState) -> dict[str, str]:
    return {"idol": prayer.idol} if prayer.idol else {}


def _pray(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.PRAYER)
    prayer = s.prayer
    assert prayer is not None
    answers = action.answers or []
    if len(answers) != len(prayer.questions):
        raise InvalidAction("confess_everything")
    if action.idol is not None and action.idol not in IDOLS.get(ctx.board.voice, ()):
        raise InvalidAction("unknown_idol")
    player = s.current_player
    s.prayers_used.append(player.id)
    prayer.answers = list(answers)
    prayer.idol = action.idol
    prayer.status = "praying"
    s.debt = None
    ctx.emit("prayer_started", player.id, amount=prayer.debt.amount, to=prayer.debt.creditor,
             reason=prayer.debt.reason, questions=prayer.questions, answers=prayer.answers, **_to(prayer))
    _advance_turn(ctx)


def _decline_prayer(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    _require_phase(s, Phase.PRAYER)
    prayer = s.prayer
    assert prayer is not None
    player = s.current_player
    debt = prayer.debt
    s.prayer = None
    s.debt = None
    ctx.emit("prayer_declined", player.id, amount=debt.amount, to=debt.creditor)
    _charge(ctx, player, debt.amount, debt.creditor, debt.reason, square=debt.square, pray=False)
    _after_move(ctx)


def _alive(s: GameState, player_id: str | None) -> str | None:
    """A creditor who went bankrupt meanwhile is paid by nobody: the money goes to the bank."""
    if player_id is None:
        return None
    try:
        return None if s.player(player_id).bankrupt else player_id
    except KeyError:
        return None


def _answer_at_once(ctx: _Ctx) -> None:
    """With only two left there is no wait, whether they were two already or somebody else has just
    gone out: praying skips turns, so the other one would play alone until God answered."""
    s = ctx.state
    if (
        s.rules.prayer_at_once_for_two
        and s.prayer is not None
        and s.prayer.status == "praying"
        and not s.finished
        and len(s.active_players()) == 2
    ):
        _resolve_prayer(ctx, at_once=True)


def _resolve_prayer(ctx: _Ctx, **how: Any) -> None:
    """``how`` (at_once) goes into the event: clients tell it differently."""
    s = ctx.state
    prayer = s.prayer
    if prayer is None or prayer.status != "praying":
        raise InvalidAction("no_prayer")
    good = sum(1 for a in prayer.answers if a == "good")
    chance = PRAYER_CHANCE[min(good, len(PRAYER_CHANCE) - 1)]
    heard = ctx.dice.shuffle(["yes"] * chance + ["no"] * (10 - chance))[0] == "yes"
    creditor = _alive(s, prayer.debt.creditor)
    if heard:
        if creditor:
            s.player(creditor).cash += prayer.debt.amount
        s.prayer = None
        ctx.emit("prayer_answered", prayer.player, amount=prayer.debt.amount, to=creditor, **_to(prayer), **how)
    else:
        prayer.status = "unanswered"
        prayer.until = None
        ctx.emit("prayer_unanswered", prayer.player, amount=prayer.debt.amount, to=creditor, **_to(prayer), **how)


def _charge_unanswered(ctx: _Ctx, player: PlayerState, prayer: PrayerState) -> None:
    """God did not answer: back in turn, the debt is charged again before rolling. Things may
    have changed meanwhile (rents earned), and the streetlights may still be there."""
    s = ctx.state
    debt = prayer.debt
    _charge(ctx, player, debt.amount, _alive(s, debt.creditor), debt.reason, square=debt.square, pray=False)
    _after_move(ctx)
    if player.bankrupt and not s.finished and s.current_player.id == player.id:
        _advance_turn(ctx)


# --------------------------------------------------------------------------
# Auctions (sealed bids are collected outside the engine and passed in on resolution)
# --------------------------------------------------------------------------


def _open_auction(ctx: _Ctx, square_id: str, opened_by: str | None) -> None:
    s = ctx.state
    if s.rules.auction_mode == "off" or square_id in s.auctioned_squares():
        return
    if s.properties[square_id].owner is not None:
        return
    s.auction_seq += 1
    key = f"a{s.auction_seq}"
    s.auctions[key] = AuctionState(
        square=square_id, min_bid=s.rules.auction_min_bid, opened_by=opened_by, turn=s.turn_number
    )
    ctx.emit("auction_opened", opened_by, auction=key, square=square_id, min_bid=s.rules.auction_min_bid)


def _resolve_auction(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    if action.player != SYSTEM_PLAYER:
        raise InvalidAction("not_allowed")
    key = action.auction or ""
    auction = s.auctions.pop(key, None)
    if auction is None:
        raise InvalidAction("unknown_auction", auction=key)
    bids = sorted(
        (b for b in action.bids or [] if b.amount >= auction.min_bid),
        key=lambda b: (-b.amount, b.order),
    )
    revealed = [{"player": b.player, "amount": b.amount} for b in bids]
    for bid in bids:
        try:
            bidder = s.player(bid.player)
        except KeyError:
            continue
        if bidder.bankrupt or bidder.cash < bid.amount:
            continue
        if s.properties[auction.square].owner is not None:
            break
        bidder.cash -= bid.amount
        s.properties[auction.square].owner = bidder.id
        ctx.emit("auction_won", bidder.id, auction=key, square=auction.square, price=bid.amount, bids=revealed)
        return
    ctx.emit("auction_no_sale", None, auction=key, square=auction.square, bids=revealed)


# --------------------------------------------------------------------------
# Trades
# --------------------------------------------------------------------------


def _execute_trade(ctx: _Ctx, action: Action) -> None:
    s = ctx.state
    offer = action.trade
    if offer is None:
        raise InvalidAction("trade_required")
    if action.player != offer.to_player:
        raise InvalidAction("not_trade_recipient")
    fee_a, fee_b = trades.check_trade(ctx.board, s, offer)
    a, b = s.player(offer.from_player), s.player(offer.to_player)
    a.cash += offer.receive_cash - offer.give_cash
    b.cash += offer.give_cash - offer.receive_cash
    for sid in offer.give_squares:
        s.properties[sid].owner = b.id
    for sid in offer.receive_squares:
        s.properties[sid].owner = a.id
    for _ in range(offer.give_jail_cards):
        b.jail_cards.append(a.jail_cards.pop(0))
    for _ in range(offer.receive_jail_cards):
        a.jail_cards.append(b.jail_cards.pop(0))
    ctx.emit("trade_executed", a.id, to=b.id, **offer.model_dump(exclude={"from_player", "to_player"}))
    for player, fee, squares in (
        (a, fee_a, [x for x in offer.receive_squares if s.properties[x].mortgaged]),
        (b, fee_b, [x for x in offer.give_squares if s.properties[x].mortgaged]),
    ):
        if fee:
            player.cash -= fee
            ctx.emit("mortgage_interest_paid", player.id, amount=fee, squares=squares)


def _management_now(state: GameState, player_id: str) -> set[ActionType]:
    """What the player may do with their properties at this moment of the game."""
    if state.finished:
        return set()
    try:
        player = state.player(player_id)
    except KeyError:
        return set()
    if player.bankrupt:
        return set()
    if state.current_player.id != player_id:
        return SQUARE_ACTIONS if state.rules.off_turn_management else set()
    if state.phase == Phase.RAISING_FUNDS:
        return _RAISING_ACTIONS
    return SQUARE_ACTIONS if state.phase in _MANAGEMENT_PHASES else set()


def group_builds(board: Board, state: GameState, player_id: str) -> dict[str, dict[str, Any]]:
    """For each group the player can build on, one level more in the streets that are behind: which, what it
    costs and, when it cannot be done, why (the client says it next to the button)."""
    if ActionType.BUILD_GROUP not in _management_now(state, player_id):
        return {}
    result = {}
    for group in board.groups:
        try:
            step = building.group_step(board, state, player_id, board.group_streets(group.id)[0].id)
        except InvalidAction:
            continue
        result[group.id] = step._asdict()
    return result


def square_actions(board: Board, state: GameState, player_id: str) -> dict[str, list[str]]:
    """For each square the player owns, the management actions that would succeed right now."""
    if state.finished or player_id not in {p.id for p in state.players if not p.bankrupt}:
        return {}
    allowed = _management_now(state, player_id)
    checks = {
        ActionType.BUILD: building.check_build,
        ActionType.SELL_BUILDING: building.check_sell,
        ActionType.MORTGAGE: building.check_mortgage,
        ActionType.UNMORTGAGE: building.check_unmortgage,
    }
    result: dict[str, list[str]] = {}
    for sid in state.owned_by(player_id):
        ok = []
        for action_type, check in checks.items():
            if action_type not in allowed:
                continue
            try:
                check(board, state, player_id, sid)
            except InvalidAction:
                continue
            ok.append(action_type.value)
        result[sid] = ok
    return result


def _find_player(state: GameState, player_id: str) -> PlayerState:
    try:
        return state.player(player_id)
    except KeyError:
        raise InvalidAction("not_in_game") from None
