"""Actions a player (or the timeout worker) can submit, and the events they produce."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ActionType(StrEnum):
    ROLL = "roll"
    BUY = "buy"
    DECLINE = "decline"
    BUILD = "build"
    BUILD_GROUP = "build_group"  # one more level in every street of `square`'s group that is behind, or none
    SELL_BUILDING = "sell_building"
    MORTGAGE = "mortgage"
    UNMORTGAGE = "unmortgage"
    PAY_JAIL_FINE = "pay_jail_fine"
    USE_JAIL_CARD = "use_jail_card"
    END_TURN = "end_turn"
    TIMEOUT = "timeout"
    RESIGN = "resign"
    # phase 2
    EXECUTE_TRADE = "execute_trade"  # the recipient accepts a trade offer
    RESOLVE_AUCTION = "resolve_auction"  # system: close an auction with the sealed bids
    PAY_DEBT = "pay_debt"
    AUTO_LIQUIDATE = "auto_liquidate"  # let the bank sell/mortgage automatically to pay the debt
    END_GAME = "end_game"  # system: the game ends now (see Action.reason); the richest wins
    PICK_STREETLIGHT = "pick_streetlight"  # «Noche de farolas»: choice 0, 1 or 2
    GO_STREETLIGHTS = "go_streetlights"  # «Noche de farolas» by choice, on your turn (streetlights_anytime)
    PRAY = "pray"  # «Perdón divino»: confess (answers) and start praying
    DECLINE_PRAYER = "decline_prayer"  # «Perdón divino»: not now; the debt goes on as usual
    RESOLVE_PRAYER = "resolve_prayer"  # system: time is up, God answers (or not)


SQUARE_ACTIONS = {
    ActionType.BUILD, ActionType.BUILD_GROUP, ActionType.SELL_BUILDING, ActionType.MORTGAGE, ActionType.UNMORTGAGE,
}
SYSTEM_PLAYER = "system"


class TradeOffer(BaseModel):
    """What ``from_player`` gives and what they want from ``to_player``."""

    from_player: str
    to_player: str
    give_cash: int = Field(default=0, ge=0, le=10_000_000)
    give_squares: list[str] = Field(default_factory=list, max_length=40)
    give_jail_cards: int = Field(default=0, ge=0, le=4)
    receive_cash: int = Field(default=0, ge=0, le=10_000_000)
    receive_squares: list[str] = Field(default_factory=list, max_length=40)
    receive_jail_cards: int = Field(default=0, ge=0, le=4)


class Bid(BaseModel):
    player: str
    amount: int = Field(ge=0)
    order: int = 0  # submission order, breaks ties (earlier wins)


class Action(BaseModel):
    type: ActionType
    player: str
    square: str | None = None
    auction: str | None = None
    trade: TradeOffer | None = None
    bids: list[Bid] | None = None
    choice: int | None = Field(default=None, ge=0, le=2)  # which streetlight
    answers: list[Literal["good", "bad"]] | None = Field(default=None, max_length=3)  # the confession
    idol: str | None = Field(default=None, max_length=20)  # and who hears it, on the boards with idols
    reason: Literal["ended_by_admin", "only_bots"] = "ended_by_admin"  # why END_GAME ends it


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
