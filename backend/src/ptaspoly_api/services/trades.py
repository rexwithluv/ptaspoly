"""Trade offers between players: created at any time, accepted or rejected whenever the other player
comes back. Nothing waits for them; the engine re-validates everything at acceptance."""

from __future__ import annotations

import secrets
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from fastapi import status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ptaspoly_engine import (
    Action,
    ActionType,
    Dice,
    InvalidAction,
    TradeOffer,
    apply_action,
    bot_accepts,
    bot_counter,
    bot_proposal,
    check_trade,
    suggest_trade,
)

from ..db import utcnow
from ..models import Game, GameParticipant, TradeOfferRow, User, of_running
from ..notifications.dispatcher import enqueue
from .games import (
    GameSettings,
    _note_payload,
    _persist,
    bump_activity,
    display_name,
    error,
    game_board,
    game_state,
    get_game,
    not_paused,
    participant_of,
    refresh_side_tables,
)

MAX_PENDING_PER_PLAYER = 5
BOT_INSISTS = 2  # times a bot asks the same person for the same squares


class TradeSide(BaseModel):
    cash: int = Field(default=0, ge=0, le=1_000_000)
    squares: list[str] = Field(default_factory=list, max_length=40)
    jail_cards: int = Field(default=0, ge=0, le=4)


class TradeIn(BaseModel):
    to: int  # participant id
    give: TradeSide = Field(default_factory=TradeSide)
    receive: TradeSide = Field(default_factory=TradeSide)
    note: str | None = Field(default=None, max_length=140)
    counter_of: str | None = Field(default=None, max_length=16)


def _payload(body: TradeIn) -> dict[str, Any]:
    return {
        "give_cash": body.give.cash, "give_squares": body.give.squares, "give_jail_cards": body.give.jail_cards,
        "receive_cash": body.receive.cash, "receive_squares": body.receive.squares,
        "receive_jail_cards": body.receive.jail_cards,
    }


def _engine_offer(game: Game, offer: TradeOfferRow) -> TradeOffer:
    by_id = {p.id: p for p in game.participants}
    return TradeOffer(
        from_player=by_id[offer.from_participant_id].engine_id,
        to_player=by_id[offer.to_participant_id].engine_id,
        **offer.payload,
    )


def _active(p: GameParticipant | None) -> bool:
    return p is not None and p.status in ("active", "dormant")


def _expires(game: Game) -> datetime:
    return utcnow() + timedelta(hours=GameSettings.model_validate(game.settings).trade_offer_hours)


def _same(payload: dict[str, Any], mirror: dict[str, Any]) -> bool:
    """Whether a counter-offer asks for exactly what the offer it answers already gives, and the other way round."""
    return all(
        sorted(a) == sorted(b) if isinstance(a, list) else a == b
        for a, b in ((payload[f"{side}_{what}"], mirror[f"{other}_{what}"])
                     for side, other in (("give", "receive"), ("receive", "give"))
                     for what in ("cash", "squares", "jail_cards"))
    )


def create_offer(db: Session, public_id: str, user: User, body: TradeIn, dice: Dice) -> TradeOfferRow:
    # the offer answered is held first and then the game, in the order accept_offer does
    original = _load_offer(db, body.counter_of) if body.counter_of else None
    game = get_game(db, public_id)
    if any(p.id == body.to and p.is_bot for p in game.participants):
        game = get_game(db, public_id, lock=True)  # a bot answers now, and its yes changes the game
    if game.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    not_paused(game)
    me = participant_of(game, user)
    target = next((p for p in game.participants if p.id == body.to), None)
    if not _active(me) or not _active(target):
        raise error("player_out")
    assert me is not None and target is not None
    if original is not None:
        if original.game_id != game.id or original.to_participant_id != me.id:
            raise error("offer_not_found", status.HTTP_404_NOT_FOUND)
        if original.status != "pending":
            raise error("offer_closed", status.HTTP_409_CONFLICT, status=original.status)
        if original.from_participant_id != target.id:
            raise error("counter_other", status.HTTP_422_UNPROCESSABLE_CONTENT)
        if _same(_payload(body), original.payload):
            raise error("counter_same", status.HTTP_422_UNPROCESSABLE_CONTENT)
    pending_mine = [o for o in game.trade_offers if o.status == "pending" and o.from_participant_id == me.id]
    if len(pending_mine) >= MAX_PENDING_PER_PLAYER:
        raise error("too_many_offers")
    row = TradeOfferRow(
        public_id=secrets.token_urlsafe(9),
        game_id=game.id,
        from_participant_id=me.id,
        to_participant_id=target.id,
        payload=_payload(body),
        note=(body.note or "").strip() or None,
        expires_at=_expires(game),
    )
    try:
        check_trade(game_board(game), game_state(game), _engine_offer(game, row))
    except InvalidAction as exc:
        raise error(exc.code, status.HTTP_422_UNPROCESSABLE_CONTENT, **exc.details) from None
    if original is not None:
        original.status, original.status_reason, original.resolved_at = "countered", None, utcnow()
        row.counter_of_id = original.id
    db.add(row)
    if target.is_bot:
        _bot_answers(db, game, row, dice)
    bump_activity(db, game)
    if target.user_id:
        enqueue(db, target.user_id, "trade_offer",
                _note_payload(game, from_name=display_name(me), counter=original is not None),
                f"trade_offer:{row.public_id}", game.id)
    refresh_side_tables(db, game)
    return row


def suggest_offer(game: Game, user: User, square: str) -> dict[str, Any] | None:
    """A fair deal to ask for someone's square, as the form would send it; None when there is none.
    Nothing is saved or sent: whoever asked reviews it first."""
    if game.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    me = participant_of(game, user)
    if not _active(me):
        raise error("player_out")
    assert me is not None
    offer = suggest_trade(game_board(game), game_state(game), me.engine_id, square)
    target = next((p for p in game.participants if offer and p.engine_id == offer.to_player), None)
    if offer is None or not _active(target):
        return None
    assert target is not None
    return {
        "to": target.id,
        "give": {"cash": offer.give_cash, "squares": offer.give_squares, "jail_cards": 0},
        "receive": {"cash": offer.receive_cash, "squares": offer.receive_squares, "jail_cards": 0},
    }


def _bot_answers(db: Session, game: Game, row: TradeOfferRow, dice: Dice) -> None:
    """A bot (#250) answers at once, so nobody waits for the worker: yes and the trade is done, the
    same trade for the money it would take, or no. The caller holds the game's lock."""
    board, state, offer = game_board(game), game_state(game), _engine_offer(game, row)
    row.resolved_at = utcnow()
    if bot_accepts(board, state, offer, offer.to_player):
        result = apply_action(board, state, Action(type=ActionType.EXECUTE_TRADE, player=offer.to_player, trade=offer),
                              dice)
        row.status = "accepted"
        _persist(db, game, result.state, result.events, auto=False, previous_turn=state.turn_number)
        return
    counter = bot_counter(board, state, offer)
    if counter is None:
        row.status, row.status_reason = "rejected", "bot"
        return
    row.status = "countered"
    db.flush()  # the counter-offer points to it
    db.add(_bot_offer(game, counter, counter_of_id=row.id))


def _bot_offer(game: Game, offer: TradeOffer, counter_of_id: int | None = None) -> TradeOfferRow:
    seat = {p.engine_id: p.id for p in game.participants}
    return TradeOfferRow(
        public_id=secrets.token_urlsafe(9), game_id=game.id,
        from_participant_id=seat[offer.from_player], to_participant_id=seat[offer.to_player],
        payload=offer.model_dump(exclude={"from_player", "to_player"}), expires_at=_expires(game),
        counter_of_id=counter_of_id,
    )


def bot_offers(db: Session, game: Game, bot: GameParticipant) -> TradeOfferRow | None:
    """After its turn, a bot takes back the offers that no longer suit it and may propose a trade to
    someone who plays: one open offer per person, and the same squares at most ``BOT_INSISTS`` times.

    The caller holds the game's lock."""
    if game.status != "active":
        return None
    board, state, now = game_board(game), game_state(game), utcnow()
    sent = list(db.scalars(
        select(TradeOfferRow).where(TradeOfferRow.game_id == game.id, TradeOfferRow.from_participant_id == bot.id)
        # whoever is answering one right now holds it: that offer is left alone
        .with_for_update(skip_locked=True)
    ))
    for row in sent:
        if row.status == "pending" and not bot_accepts(board, state, _engine_offer(game, row), bot.engine_id):
            row.status, row.resolved_at = "cancelled", now
    busy = {o.to_participant_id for o in sent if o.status == "pending"}
    people = {p.engine_id: p for p in game.participants if not p.is_bot and _active(p) and p.id not in busy}
    asked = Counter((o.to_participant_id, frozenset(o.payload["receive_squares"])) for o in sent
                    if o.status != "accepted")
    engine_id = {p.id: p.engine_id for p in game.participants}
    offer = bot_proposal(board, state, bot.engine_id, set(people),
                         {(engine_id[to], squares) for (to, squares), n in asked.items() if n >= BOT_INSISTS})
    row = None
    if offer is not None:
        row = _bot_offer(game, offer)
        db.add(row)
        target = people[offer.to_player]
        if target.user_id:
            enqueue(db, target.user_id, "trade_offer", _note_payload(game, from_name=display_name(bot)),
                    f"trade_offer:{row.public_id}", game.id)
        bump_activity(db, game)
    refresh_side_tables(db, game)
    return row


def _load_offer(db: Session, offer_id: str) -> TradeOfferRow:
    offer = db.scalar(select(TradeOfferRow).where(TradeOfferRow.public_id == offer_id).with_for_update())
    if offer is None:
        raise error("offer_not_found", status.HTTP_404_NOT_FOUND)
    return offer


def _notify_result(db: Session, game: Game, offer: TradeOfferRow, result: str) -> None:
    sender = next((p for p in game.participants if p.id == offer.from_participant_id), None)
    receiver = next((p for p in game.participants if p.id == offer.to_participant_id), None)
    if sender and sender.user_id:
        enqueue(db, sender.user_id, "trade_result",
                _note_payload(game, result=result, to_name=display_name(receiver)),
                f"trade_result:{offer.public_id}", game.id)


def accept_offer(db: Session, offer_id: str, user: User, dice: Dice) -> tuple[Game, TradeOfferRow]:
    offer = _load_offer(db, offer_id)
    game = db.get(Game, offer.game_id)
    assert game is not None
    game = get_game(db, game.public_id, lock=True)
    me = participant_of(game, user)
    if me is None or me.id != offer.to_participant_id:
        raise error("offer_not_found", status.HTTP_404_NOT_FOUND)
    if offer.status != "pending":
        raise error("offer_closed", status.HTTP_409_CONFLICT, status=offer.status)
    not_paused(game)
    now = utcnow()
    if offer.expires_at <= now:
        offer.status, offer.resolved_at = "expired", now
        db.commit()
        raise error("offer_closed", status.HTTP_409_CONFLICT, status="expired")
    if game.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    state = game_state(game)
    try:
        result = apply_action(
            game_board(game), state,
            Action(type=ActionType.EXECUTE_TRADE, player=me.engine_id, trade=_engine_offer(game, offer)), dice,
        )
    except InvalidAction as exc:
        offer.status, offer.status_reason, offer.resolved_at = "invalid", exc.code, now
        bump_activity(db, game)
        db.commit()
        raise error(exc.code, status.HTTP_422_UNPROCESSABLE_CONTENT, **exc.details) from None
    offer.status, offer.resolved_at = "accepted", now
    _persist(db, game, result.state, result.events, auto=False, previous_turn=state.turn_number)
    _notify_result(db, game, offer, "accepted")
    return game, offer


def reject_offer(db: Session, offer_id: str, user: User) -> TradeOfferRow:
    return _close(db, offer_id, user, recipient=True, new_status="rejected")


def cancel_offer(db: Session, offer_id: str, user: User) -> TradeOfferRow:
    return _close(db, offer_id, user, recipient=False, new_status="cancelled")


def _close(db: Session, offer_id: str, user: User, recipient: bool, new_status: str) -> TradeOfferRow:
    offer = _load_offer(db, offer_id)
    game = db.get(Game, offer.game_id)
    assert game is not None
    me = participant_of(game, user)
    expected = offer.to_participant_id if recipient else offer.from_participant_id
    if me is None or me.id != expected:
        raise error("offer_not_found", status.HTTP_404_NOT_FOUND)
    if offer.status != "pending":
        raise error("offer_closed", status.HTTP_409_CONFLICT, status=offer.status)
    offer.status, offer.resolved_at = new_status, utcnow()
    bump_activity(db, game)
    if recipient:
        _notify_result(db, game, offer, new_status)
    refresh_side_tables(db, game)
    return offer


def list_offers(game: Game, user: User) -> list[dict[str, Any]]:
    me = participant_of(game, user)
    if me is None:
        return []
    mine = [o for o in game.trade_offers if me.id in (o.from_participant_id, o.to_participant_id)]
    pending = [o for o in mine if o.status == "pending"]
    recent = [o for o in mine if o.status != "pending"][-10:]
    return [serialize_offer(o, me, game) for o in [*pending, *reversed(recent)]]


def _side(payload: dict[str, Any], side: str) -> dict[str, Any]:
    return {what: payload[f"{side}_{what}"] for what in ("cash", "squares", "jail_cards")}


def _answered(o: TradeOfferRow, game: Game) -> dict[str, Any] | None:
    """The offer that a counter-offer answers, seen from the counter-offer's side, to say what changes."""
    if o.counter_of_id is None:
        return None
    before = next((x for x in game.trade_offers if x.id == o.counter_of_id), None)
    # before v3 a counter-offer could go to somebody else, who never saw the offer it answered
    if before is None or before.from_participant_id != o.to_participant_id:
        return None
    return {"give": _side(before.payload, "receive"), "receive": _side(before.payload, "give")}


def serialize_offer(o: TradeOfferRow, me: GameParticipant, game: Game) -> dict[str, Any]:
    return {
        "id": o.public_id,
        "from": o.from_participant_id,
        "to": o.to_participant_id,
        "incoming": o.to_participant_id == me.id,
        "give": _side(o.payload, "give"),
        "receive": _side(o.payload, "receive"),
        "answers": _answered(o, game),
        "note": o.note,
        "status": o.status,
        "reason": o.status_reason,
        "created_at": o.created_at.isoformat(),
        "expires_at": o.expires_at.isoformat(),
        "resolved_at": o.resolved_at.isoformat() if o.resolved_at else None,
    }


def expire_offers(db: Session, now: datetime | None = None, limit: int = 100) -> int:
    now = now or utcnow()
    rows = list(db.scalars(
        select(TradeOfferRow)
        .where(TradeOfferRow.status == "pending", TradeOfferRow.expires_at <= now, of_running(TradeOfferRow.game_id))
        .limit(limit)
        .with_for_update(skip_locked=True)
    ))
    for offer in rows:
        offer.status, offer.resolved_at = "expired", now
        game = db.get(Game, offer.game_id)
        if game is not None:
            bump_activity(db, game)
            _notify_result(db, game, offer, "expired")
    db.commit()
    return len(rows)
