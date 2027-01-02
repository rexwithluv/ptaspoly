"""«Perdón divino»: when a prayer's time is up, the server asks God (RESOLVE_PRAYER).

The engine has no clock: ``games.prayer_until`` says when the answer is due, and the worker sends
the system action then, like it closes auctions at their deadline.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ptaspoly_engine import SYSTEM_PLAYER, Action, ActionType, Dice, InvalidAction, apply_action

from ..db import utcnow
from ..models import Game
from .games import _persist, game_board, game_state


def resolve(db: Session, game: Game, dice: Dice) -> bool:
    """Answer the prayer under way in ``game`` (the caller holds the row lock). False if there was none."""
    state = game_state(game)
    if game.status != "active" or state.prayer is None or state.prayer.status != "praying":
        game.prayer_until = None
        return False
    try:
        result = apply_action(game_board(game), state, Action(type=ActionType.RESOLVE_PRAYER, player=SYSTEM_PLAYER), dice)
    except InvalidAction:
        game.prayer_until = None
        return False
    _persist(db, game, result.state, result.events, auto=False, previous_turn=state.turn_number)
    return True


def resolve_due(db: Session, dice: Dice, now: datetime | None = None, limit: int = 20) -> int:
    now = now or utcnow()
    due = list(db.scalars(
        select(Game)
        .where(Game.prayer_until.is_not(None), Game.paused_at.is_(None), Game.prayer_until <= now)
        .order_by(Game.prayer_until)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ))
    answered = sum(1 for game in due if resolve(db, game, dice))
    db.commit()
    return answered
