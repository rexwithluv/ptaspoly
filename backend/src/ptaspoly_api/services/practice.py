"""The practice game (v3): you and two bots, to learn how to play.

A real game, with the same engine and the same screen, and ``games.practice`` set. What changes:
- the bots play in the same request as your move (``advance``), without waiting for the worker, which
  only goes on with them if that was cut short;
- there is no clock on your turn and it sends no notices (``_persist`` and ``enqueue``);
- it counts for nothing (``models.COUNTS``);
- one per person: a new one takes the place of the one before, and a week untouched deletes it.
"""

from __future__ import annotations

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ptaspoly_engine import Dice, Rules, list_jails

from ..db import utcnow
from ..i18n import t
from ..models import Game, GameEvent, User
from ..settings import get_settings
from . import bots
from .games import GameSettings, create_game, error, start_game
from .retention import delete_games, practice_of

BOTS = 2
ROUNDS = 10
JAIL = "grandma"  # the family one (config/jails.yaml)
LONGEST = 7 * 24  # hours, for what cannot go without a deadline
MAX_BOT_TURNS = 12  # in one request; far more than there are between two turns of yours


def start(db: Session, user: User, dice: Dice) -> Game:
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())  # two taps at once: one after the other
    delete_games(db, practice_of(db, user.id))
    cfg = get_settings()
    game = create_game(db, user, t(user.locale, "practice.name"), None, GameSettings(
        rules=Rules(max_rounds=ROUNDS), max_players=BOTS + 1, reminder_at_pct=0,
        auction_hours=LONGEST, trade_offer_hours=LONGEST,
        jail=JAIL if JAIL in list_jails(cfg.config_dir, cfg.default_board) else None,
    ), None)
    game.practice = True
    for _ in range(BOTS):
        bots.add_bot(db, game, user)
    start_game(db, game, user, dice)
    advance(db, game, dice)  # a bot may go first
    return game


def advance(db: Session, game: Game, dice: Dice) -> list[GameEvent]:
    """The bots bid and play until it is the person's turn. Returns what happened. The caller holds
    the game's lock."""
    seen = db.scalar(select(func.max(GameEvent.seq)).where(GameEvent.game_id == game.id)) or 0
    for _ in range(MAX_BOT_TURNS):
        _bid(db, game, dice)
        current = next((p for p in game.participants if p.id == game.current_participant_id), None)
        if game.status != "active" or current is None or not current.is_bot:
            break
        bots.play_turn(db, game, dice)
    return list(db.scalars(
        select(GameEvent).where(GameEvent.game_id == game.id, GameEvent.seq > seen).order_by(GameEvent.seq)))


def _bid(db: Session, game: Game, dice: Dice) -> None:
    for auction in list(game.auctions):
        if game.status != "active":
            break
        answered = {b.participant_id for b in auction.bids}
        waiting = {p.id for p in game.participants if p.is_bot and p.status in ("active", "dormant")} - answered
        if auction.status == "open" and waiting:
            bots.answer(db, game, auction, waiting, dice, utcnow())


def leave(db: Session, game: Game) -> None:
    """«Dejar la práctica»: nothing of it is kept."""
    if not game.practice:
        raise error("not_practice", status.HTTP_409_CONFLICT)
    delete_games(db, [game.id])
