"""Consistency checks for a saved game state.

Used by the random simulations, by the saved-game compatibility tests and by
``ptaspoly_api.cli check-games``, which runs before every new release starts serving.
"""

from __future__ import annotations

from .board import Board
from .engine import allowed_actions, group_builds, square_actions
from .state import HOTEL_LEVEL, GameState, Phase


def check_invariants(board: Board, state: GameState) -> list[str]:
    """Return the problems found (an empty list means the state is sound)."""
    problems: list[str] = []
    ids = [p.id for p in state.players]
    if len(set(ids)) != len(ids):
        problems.append("duplicate player ids")
    if not 0 <= state.current < len(state.players):
        return [*problems, f"current player index {state.current} out of range"]

    ownable = {s.id for s in board.ownable_squares()}
    if set(state.properties) != ownable:
        missing, extra = ownable - set(state.properties), set(state.properties) - ownable
        problems.append(f"properties do not match the board (missing {sorted(missing)}, extra {sorted(extra)})")

    houses = hotels = 0
    for sid, prop in state.properties.items():
        if not 0 <= prop.level <= HOTEL_LEVEL:
            problems.append(f"{sid}: building level {prop.level}")
        if prop.owner is not None:
            if prop.owner not in ids:
                problems.append(f"{sid}: owned by unknown player {prop.owner}")
            elif state.player(prop.owner).bankrupt:
                problems.append(f"{sid}: owned by bankrupt player {prop.owner}")
        if prop.level and (prop.owner is None or prop.mortgaged):
            problems.append(f"{sid}: buildings on an unowned or mortgaged property")
        if prop.level == HOTEL_LEVEL:
            hotels += 1
        else:
            houses += prop.level
    if state.rules.limited_buildings:
        if state.houses_left + houses != state.rules.house_supply:
            problems.append("house supply does not add up")
        if state.hotels_left + hotels != state.rules.hotel_supply:
            problems.append("hotel supply does not add up")

    for p in state.players:
        if p.cash < 0:
            problems.append(f"{p.id}: negative cash {p.cash}")
        if not 0 <= p.position < board.size:
            problems.append(f"{p.id}: position {p.position} off the board")
        if p.bankrupt and p.cash != 0:
            problems.append(f"{p.id}: bankrupt with {p.cash} pesetas")
        for card in p.jail_cards:
            if not any(card in [c.id for c in d.cards] for d in board.decks.values()):
                problems.append(f"{p.id}: unknown jail card {card}")

    if len(set(state.drinks)) != len(state.drinks):
        problems.append("somebody has two drinks")
    for pid in state.drinks:
        if pid not in ids or state.player(pid).bankrupt:
            problems.append(f"a drink in the hand of {pid}, who is not playing")

    for deck_id, deck in state.decks.items():
        if deck_id not in board.decks:
            problems.append(f"unknown deck {deck_id}")
            continue
        known = {c.id for c in board.decks[deck_id].cards}
        if not set(deck.order) <= known:
            problems.append(f"deck {deck_id}: unknown cards {sorted(set(deck.order) - known)}")
        if deck.order and not 0 <= deck.position < len(deck.order):
            problems.append(f"deck {deck_id}: position {deck.position} out of range")

    for aid, auction in state.auctions.items():
        prop = state.properties.get(auction.square)
        if prop is None:
            problems.append(f"auction {aid}: unknown square {auction.square}")
        elif prop.owner is not None:
            problems.append(f"auction {aid}: {auction.square} already has an owner")

    if state.finished:
        return problems
    if state.current_player.bankrupt:
        problems.append("the current player is bankrupt")
    if state.phase == Phase.AWAITING_BUY:
        prop = state.properties.get(state.pending_buy or "")
        if prop is None or prop.owner is not None:
            problems.append(f"awaiting a purchase of {state.pending_buy!r}, which is not for sale")
    if state.phase == Phase.RAISING_FUNDS and state.debt is None:
        problems.append("raising funds without a debt")
    if state.debt is not None and state.debt.amount <= 0:
        problems.append(f"debt of {state.debt.amount}")
    if len(state.active_players()) < 2:
        problems.append("fewer than two players left in an unfinished game")

    # the engine must be able to answer what each player can do
    for p in state.active_players():
        try:
            allowed_actions(board, state, p.id)
            square_actions(board, state, p.id)
            group_builds(board, state, p.id)
        except Exception as exc:  # noqa: BLE001 - any crash here is the finding
            problems.append(f"{p.id}: cannot list actions ({type(exc).__name__}: {exc})")
    return problems
