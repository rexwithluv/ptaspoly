"""Sealed-bid auctions with a deadline.

Bids live in their own table: bidding never touches the game row, so it never causes version
conflicts with the player whose turn it is. The engine only sees the bids when the auction is
resolved: at the deadline (worker) or as soon as everyone it waits for has answered (who is on
autopilot or on holiday is not waited for: ``awaited_in_auctions``).
"""

from __future__ import annotations

from datetime import datetime

from fastapi import status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from ptaspoly_engine import SYSTEM_PLAYER, Action, ActionType, Bid, Dice, InvalidAction, apply_action

from ..db import utcnow
from ..models import AuctionBid, AuctionRow, Game, GameParticipant, User, of_running
from .games import (
    _persist,
    awaited_in_auctions,
    bump_activity,
    error,
    game_board,
    game_state,
    get_game,
    not_paused,
    participant_of,
)


def _auction(db: Session, game: Game, key: str, lock: bool = False) -> AuctionRow:
    stmt = select(AuctionRow).where(AuctionRow.game_id == game.id, AuctionRow.auction_key == key)
    if lock:
        stmt = stmt.with_for_update()
    auction = db.scalar(stmt)
    if auction is None:
        raise error("unknown_auction", status.HTTP_404_NOT_FOUND)
    return auction


def place_bid(db: Session, public_id: str, key: str, user: User, amount: int | None, dice: Dice) -> Game:
    """``amount=None`` means "I pass". Bids can be changed until the auction closes."""
    game = get_game(db, public_id)
    me = participant_of(game, user)
    if me is None or me.status not in ("active", "dormant"):
        raise error("player_out", status.HTTP_403_FORBIDDEN)
    not_paused(game)
    auction = _auction(db, game, key, lock=True)
    now = utcnow()
    if auction.status != "open" or auction.ends_at <= now:
        raise error("auction_closed", status.HTTP_409_CONFLICT)
    state = game_state(game)
    engine_auction = state.auctions.get(key)
    if engine_auction is None:
        raise error("auction_closed", status.HTTP_409_CONFLICT)
    if amount is not None:
        if amount < engine_auction.min_bid:
            raise error("bid_too_low", status.HTTP_422_UNPROCESSABLE_CONTENT, min_bid=engine_auction.min_bid)
        if amount > state.player(me.engine_id).cash:
            raise error("bid_too_high", status.HTTP_422_UNPROCESSABLE_CONTENT)
    bid = next((b for b in auction.bids if b.participant_id == me.id), None)
    if bid is None:
        auction.bids.append(AuctionBid(participant_id=me.id, amount=amount, created_at=now, updated_at=now))
    else:
        bid.amount, bid.updated_at = amount, now
    bump_activity(db, game)
    db.flush()
    if awaited_in_auctions(game, now) <= {b.participant_id for b in auction.bids}:
        game = get_game(db, public_id, lock=True)
        resolve(db, game, auction, dice)
    return game


def resolve(db: Session, game: Game, auction: AuctionRow, dice: Dice) -> None:
    """Close an auction. The caller holds the game row lock."""
    now = utcnow()
    state = game_state(game)
    if game.status != "active" or auction.auction_key not in state.auctions:
        auction.status, auction.resolved_at = "cancelled", now
        return
    by_id = {p.id: p for p in game.participants}
    ordered = sorted((b for b in auction.bids if b.amount is not None), key=lambda b: (b.updated_at, b.id))
    bids = [Bid(player=by_id[b.participant_id].engine_id, amount=b.amount, order=i)
            for i, b in enumerate(ordered) if b.amount is not None and b.participant_id in by_id]
    try:
        result = apply_action(
            game_board(game), state,
            Action(type=ActionType.RESOLVE_AUCTION, player=SYSTEM_PLAYER, auction=auction.auction_key, bids=bids),
            dice,
        )
    except InvalidAction:
        auction.status, auction.resolved_at = "cancelled", now
        return
    auction.status, auction.resolved_at = "resolved", now
    won = next((e for e in result.events if e.kind == "auction_won"), None)
    if won:
        winner = next((p for p in game.participants if p.engine_id == won.player), None)
        auction.winner_participant_id = winner.id if winner else None
        auction.price = won.data["price"]
    _persist(db, game, result.state, result.events, auto=False, previous_turn=state.turn_number)


def resolve_due(db: Session, dice: Dice, now: datetime | None = None, limit: int = 20) -> int:
    now = now or utcnow()
    due = list(db.scalars(
        select(AuctionRow)
        .where(AuctionRow.status == "open", AuctionRow.ends_at <= now, of_running(AuctionRow.game_id))
        .order_by(AuctionRow.ends_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ))
    for auction in due:
        game = db.scalar(select(Game).where(Game.id == auction.game_id).with_for_update())
        if game is not None:
            resolve(db, game, auction, dice)
    db.commit()
    return len(due)


def resolve_answered(db: Session, dice: Dice, now: datetime | None = None, limit: int = 20) -> int:
    """Close the open auctions with nobody left to wait for (#365): the last person missing went on
    autopilot, on holiday or out of the game, so no bid of theirs will come to close it."""
    now = now or utcnow()
    missing = (
        exists()
        .where(
            GameParticipant.game_id == AuctionRow.game_id,
            GameParticipant.status.in_(("active", "dormant")),
            GameParticipant.autopilot.is_(False),
            ~exists().where(User.id == GameParticipant.user_id, User.away_until > now),
            ~exists().where(AuctionBid.auction_id == AuctionRow.id, AuctionBid.participant_id == GameParticipant.id),
        )
        .correlate(AuctionRow)
    )
    ready = list(db.scalars(
        select(AuctionRow.id).where(
            AuctionRow.status == "open", AuctionRow.ends_at > now, ~missing, of_running(AuctionRow.game_id))
        .order_by(AuctionRow.id).limit(limit)
    ))
    done = 0
    for auction_id in ready:
        # a new snapshot, taken after the lock: a bid sent meanwhile is seen, never lost
        db.commit()
        db.expire_all()
        auction = db.scalar(
            select(AuctionRow).where(AuctionRow.id == auction_id, AuctionRow.status == "open")
            .with_for_update(skip_locked=True)
        )
        if auction is not None:
            game = db.scalar(select(Game).where(Game.id == auction.game_id).with_for_update())
            if game is not None and awaited_in_auctions(game, now) <= {b.participant_id for b in auction.bids}:
                resolve(db, game, auction, dice)
                done += 1
    db.commit()
    return done
