"""End-to-end test helpers: scripted dice and game set-up. NEVER available in production.

Mounted only when PTASPOLY_TEST_MODE=true AND the public URL is localhost (create_app refuses
to start otherwise). The e2e scenarios use them to reach rare situations quickly (a debt,
Cruising, a full colour group, the end of a game) instead of rolling until they happen.
"""

from __future__ import annotations

from collections import deque
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ptaspoly_engine import Dice, GameState, SecureDice, check_invariants

from ..db import get_db, utcnow
from ..models import User
from ..security import get_account_user, get_current_user
from ..services import games as svc

router = APIRouter(prefix="/test", tags=["testing"])


class EncounterIn(BaseModel):
    tip: Literal[50, 100, 200, 500] = 100
    drink: bool = False


class ScriptedDice(Dice):
    """Rolls the queued values first, then real random dice. Shuffles stay random, except running into
    somebody on the way out of jail (Board.encounter): only when a test asks for it."""

    def __init__(self) -> None:
        self.queue: deque[tuple[int, int]] = deque()
        self.real = SecureDice()
        self.encounter: EncounterIn | None = None

    def roll(self) -> tuple[int, int]:
        return self.queue.popleft() if self.queue else self.real.roll()

    def shuffle(self, items):
        if "met" in items:
            return ["met" if self.encounter else "no"]
        if self.encounter and "drink" in items:
            wanted, self.encounter = self.encounter, None
            return ["drink" if wanted.drink else "no"]
        if self.encounter and str(self.encounter.tip) in items and set(items) <= {"50", "100", "200", "500"}:
            return [str(self.encounter.tip)]
        return self.real.shuffle(items)


dice = ScriptedDice()


class DiceIn(BaseModel):
    rolls: list[tuple[int, int]] = Field(min_length=1, max_length=50)


@router.post("/dice", status_code=status.HTTP_204_NO_CONTENT)
def queue_dice(body: DiceIn, user: User = Depends(get_current_user)):
    """Replace the queue of upcoming rolls (leftovers from an earlier run never leak in)."""
    for a, b in body.rolls:
        if not (1 <= a <= 6 and 1 <= b <= 6):
            raise svc.error("bad_dice")
    dice.queue.clear()
    dice.queue.extend(body.rolls)


@router.post("/encounter", status_code=status.HTTP_204_NO_CONTENT)
def queue_encounter(body: EncounterIn, user: User = Depends(get_current_user)):
    """The next one to leave Cruising on the BoyBerry board runs into Trakatrá."""
    dice.encounter = body


@router.post("/confirm-days-over", status_code=status.HTTP_204_NO_CONTENT)
def confirm_days_over(user: User = Depends(get_account_user), db: Session = Depends(get_db)):
    """The days to confirm your address ended a moment ago (v3)."""
    user.verify_by = utcnow()
    db.commit()


class PlayerPatch(BaseModel):
    cash: int | None = Field(default=None, ge=0)
    position: int | None = Field(default=None, ge=0)
    in_jail: bool | None = None


class PropertyPatch(BaseModel):
    owner: str | None = None  # engine id, or null for the bank
    level: int = Field(default=0, ge=0, le=5)
    mortgaged: bool = False


class StateIn(BaseModel):
    players: dict[str, PlayerPatch] = Field(default_factory=dict)
    properties: dict[str, PropertyPatch] = Field(default_factory=dict)


class HeavenDice(Dice):
    """Decides how God answers: «yes» or «no» comes first in the prayer's draw."""

    def __init__(self, heard: bool) -> None:
        self.heard = heard

    def roll(self) -> tuple[int, int]:
        return dice.roll()

    def shuffle(self, items):
        if "yes" in items:
            return sorted(items, reverse=self.heard)  # "yes" > "no"
        return dice.shuffle(items)


class PrayerIn(BaseModel):
    heard: bool


@router.post("/games/{public_id}/prayer")
def answer_prayer(public_id: str, body: PrayerIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """«Perdón divino»: answer the prayer under way now, as God decides in ``heard``."""
    from ..services import prayers

    game = svc.get_game(db, public_id, lock=True)
    if svc.participant_of(game, user) is None:
        raise svc.error("not_in_game", status.HTTP_403_FORBIDDEN)
    if not prayers.resolve(db, game, HeavenDice(body.heard)):
        raise svc.error("no_prayer")
    db.commit()
    db.refresh(game)
    return svc.serialize_game(game, user, db=db)


@router.post("/games/{public_id}/state")
def patch_state(public_id: str, body: StateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Change money, positions and owners of a running game; the result must pass the invariants."""
    game = svc.get_game(db, public_id, lock=True)
    if svc.participant_of(game, user) is None:
        raise svc.error("not_in_game", status.HTTP_403_FORBIDDEN)
    state = svc.game_state(game)
    for pid, patch in body.players.items():
        player = state.player(pid)
        for field, value in patch.model_dump(exclude_none=True).items():
            setattr(player, field, value)
        if patch.in_jail is False:
            player.jail_attempts = 0
    for sid, patch in body.properties.items():
        if sid not in state.properties:
            raise svc.error("unknown_square")
        state.properties[sid] = state.properties[sid].model_copy(update=patch.model_dump())
    state = GameState.model_validate(state.model_dump())
    problems = check_invariants(svc.game_board(game), state)
    if problems:
        raise svc.error("invalid_test_state", problems=problems)
    game.state = state.model_dump(mode="json")
    game.version += 1
    game.activity = (game.activity or 0) + 1
    db.commit()
    db.refresh(game)
    return svc.serialize_game(game, user, db=db)
