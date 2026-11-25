"""Actions a player (or the timeout worker) can submit, and the events they produce."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ActionType(StrEnum):
    ROLL = "roll"
    BUY = "buy"
    DECLINE = "decline"
    BUILD = "build"
    SELL_BUILDING = "sell_building"
    MORTGAGE = "mortgage"
    UNMORTGAGE = "unmortgage"
    PAY_JAIL_FINE = "pay_jail_fine"
    USE_JAIL_CARD = "use_jail_card"
    END_TURN = "end_turn"
    TIMEOUT = "timeout"
    RESIGN = "resign"


SQUARE_ACTIONS = {ActionType.BUILD, ActionType.SELL_BUILDING, ActionType.MORTGAGE, ActionType.UNMORTGAGE}


class Action(BaseModel):
    type: ActionType
    player: str
    square: str | None = None


class Event(BaseModel):
    """Something that happened. Carries data only; texts are rendered by clients per locale."""

    kind: str
    player: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class InvalidAction(Exception):  # noqa: N818 - domain naming
    """The action is not allowed in the current state. ``code`` is a stable, translatable key."""

    def __init__(self, code: str, **details: Any) -> None:
        super().__init__(code)
        self.code = code
        self.details = details
