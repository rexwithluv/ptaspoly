"""Bots (#250): seats the server plays, added by whoever created the room.

A bot is a ``GameParticipant`` with ``is_bot`` and no account (``user_id`` NULL), so it never
gets notices, never shows up among friends or anyone's stats and cannot write on the wall. Its
choices come from the engine (``ptaspoly_engine.bots``): it plays like «play for me», but buys
when it keeps a reserve, builds on its complete groups and pays its own debts. The worker plays its turn at its next round,
as it does for «play for me» (its deadline is "now"), bids for it in every open auction and
closes the game if only bots are left in it. Bots trade: they answer an offer at once, close deals
among themselves in their own turn and propose others to people (see services.trades).
"""

from __future__ import annotations

import secrets
from collections import defaultdict
from datetime import datetime

from fastapi import status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from ptaspoly_engine import (
    Action,
    ActionType,
    Dice,
    InvalidAction,
    apply_action,
    bot_action,
    bot_bid,
    bot_proposal,
)

from ..db import utcnow
from ..models import AuctionBid, AuctionRow, Game, GameEvent, GameParticipant, User, of_running
from .bot_names import BOT_NAMES
from .games import (
    GameSettings,
    _persist,
    awaited_in_auctions,
    bump_activity,
    end_game,
    error,
    game_board,
    game_state,
)
from .pieces import is_free, pieces_of, seat_piece
from .trades import bot_offers

MAX_TURN_STEPS = 200  # more than a turn that builds everything on the board takes; only guards against a loop
MAX_DEALS = 2  # trades a bot closes with other bots in one turn


def _taken_names(game: Game) -> set[str]:
    names = {p.bot_name for p in game.participants if p.is_bot}
    names |= {p.user.display_name for p in game.participants if p.user is not None}
    return {n.casefold() for n in names if n}


def add_bot(db: Session, game: Game, user: User) -> GameParticipant:
    """The creator seats a bot in a free seat of the room, with a free name and a free piece."""
    if game.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    if game.created_by != user.id:
        raise error("only_creator_can_add_bots", status.HTTP_403_FORBIDDEN)
    if len(game.participants) >= GameSettings.model_validate(game.settings).max_players:
        raise error("game_full", status.HTTP_409_CONFLICT)
    taken = _taken_names(game)
    names = [n for n in BOT_NAMES if n.casefold() not in taken]
    pieces = [p for p in pieces_of(game.board_id) if is_free(game, p)]
    if not names or not pieces:  # pragma: no cover - more names and pieces than seats
        raise error("game_full", status.HTTP_409_CONFLICT)
    rng = secrets.SystemRandom()
    bot = GameParticipant(game_id=game.id, user_id=None, is_bot=True, bot_name=rng.choice(names),
                          piece=rng.choice(pieces))
    game.participants.append(bot)
    game.version += 1
    game.activity = (game.activity or 0) + 1
    db.flush()
    return bot


def rematch_bots(game: Game, old: Game, invite: set[int] | None = None) -> None:
    """A rematch seats the bots of the finished game again, with the same name and, on the same kind of board, the same piece: all of
    them, or only the ones picked in «Nueva partida» (``invite``, participant ids of the old game)."""
    seats = GameSettings.model_validate(game.settings).max_players
    for p in old.participants:
        if len(game.participants) >= seats:
            break
        if p.is_bot and (invite is None or p.id in invite) and (piece := seat_piece(game, p.piece)):
            game.participants.append(GameParticipant(game_id=game.id, user_id=None, is_bot=True,
                                                     bot_name=p.bot_name, piece=piece))


def humans_in(game: Game) -> bool:
    """Someone with an account is still playing (not bankrupt, not gone)."""
    state = game_state(game)
    out = {pl.id for pl in state.players if pl.bankrupt}
    return any(not p.is_bot and p.engine_id not in out for p in game.participants)


def play_turn(db: Session, game: Game, dice: Dice) -> list[GameEvent]:
    """Play the bot's whole turn at once (the caller holds the row lock), as one change.

    With nobody but bots left in the game it ends instead, like the administration's «end the
    game»: the richest wins. Bots alone could go on for ever, and nobody is watching.
    """
    if not humans_in(game):
        return end_game(db, game, dice)
    board, state = game_board(game), game_state(game)
    bot = state.current_player.id
    previous_turn = state.turn_number
    others = {p.engine_id for p in game.participants if p.is_bot and p.engine_id != bot}
    events, deals = [], 0
    for _ in range(MAX_TURN_STEPS):
        if state.finished or state.turn_number != previous_turn:
            break
        action = bot_action(board, state, bot, dice)
        if action is None:  # pragma: no cover - it is always its turn here
            break
        if action.type == ActionType.END_TURN and deals < MAX_DEALS:
            deal = bot_proposal(board, state, bot, others)  # it only proposes what the other bot wants too
            if deal is not None:
                action, deals = Action(type=ActionType.EXECUTE_TRADE, player=deal.to_player, trade=deal), deals + 1
        try:
            result = apply_action(board, state, action, dice)
        except InvalidAction:  # pragma: no cover - never seen; the safest steps finish the turn
            result = apply_action(board, state, Action(type=ActionType.TIMEOUT, player=bot), dice)
        state = result.state
        events += result.events
    else:  # pragma: no cover - same guard
        result = apply_action(board, state, Action(type=ActionType.TIMEOUT, player=bot), dice)
        state, events = result.state, events + result.events
    saved = _persist(db, game, state, events, auto=False, previous_turn=previous_turn)
    seat = next(p for p in game.participants if p.engine_id == bot)
    if seat.status in ("active", "dormant"):
        bot_offers(db, game, seat)
    return saved


def bid_open_auctions(db: Session, dice: Dice, now: datetime | None = None, limit: int = 50) -> int:
    """Every bot still in answers every open auction of its game it has not answered yet; an
    auction everyone awaited has answered closes at once, as when a person sends the last bid."""
    now = now or utcnow()
    pending = db.execute(
        select(AuctionRow.id, GameParticipant.id)
        .join(GameParticipant, GameParticipant.game_id == AuctionRow.game_id)
        .where(
            AuctionRow.status == "open", AuctionRow.ends_at > now, of_running(AuctionRow.game_id),
            GameParticipant.is_bot.is_(True), GameParticipant.status.in_(("active", "dormant")),
            ~exists().where(AuctionBid.auction_id == AuctionRow.id, AuctionBid.participant_id == GameParticipant.id),
        )
        .limit(limit)
    ).all()
    by_auction: dict[int, list[int]] = defaultdict(list)
    for auction_id, participant_id in pending:
        by_auction[auction_id].append(participant_id)
    done = 0
    for auction_id, bot_ids in by_auction.items():
        auction = db.get(AuctionRow, auction_id)
        if auction is None:  # pragma: no cover - deleted meanwhile
            continue
        game = db.scalar(select(Game).where(Game.id == auction.game_id).with_for_update(skip_locked=True))
        if game is None or game.status != "active":
            continue
        done += answer(db, game, auction, set(bot_ids), dice, now)
    db.commit()
    return done


def answer(db: Session, game: Game, auction: AuctionRow, bot_ids: set[int], dice: Dice, now: datetime) -> int:
    """These bots bid in one auction, and it closes if nobody else is awaited. The caller holds the
    game's lock."""
    from .auctions import resolve  # noqa: PLC0415 - auctions imports games, as this module does

    db.refresh(auction, with_for_update=True)
    if auction.status != "open":
        return 0
    board, state = game_board(game), game_state(game)
    answered = {b.participant_id for b in auction.bids}
    done = 0
    for p in game.participants:
        if p.id in bot_ids and p.id not in answered:
            amount = bot_bid(board, state, p.engine_id, auction.auction_key, dice)
            auction.bids.append(AuctionBid(participant_id=p.id, amount=amount, created_at=now, updated_at=now))
            answered.add(p.id)
            done += 1
    bump_activity(db, game)
    db.flush()
    if awaited_in_auctions(game, now) <= answered:
        resolve(db, game, auction, dice)
    return done
