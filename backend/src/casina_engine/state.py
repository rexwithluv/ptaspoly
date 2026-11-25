"""Serializable game state."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class Phase(StrEnum):
    AWAITING_ROLL = "awaiting_roll"
    IN_JAIL = "in_jail"
    AWAITING_BUY = "awaiting_buy"
    MANAGE = "manage"
    FINISHED = "finished"


HOTEL_LEVEL = 5


class Rules(BaseModel):
    """Per-game settings that affect the rules engine."""

    starting_cash: int = Field(default=1500, ge=100, le=100_000)
    salary: int = Field(default=200, ge=0, le=10_000)
    jail_fine: int = Field(default=50, ge=0, le=10_000)
    max_jail_attempts: int = Field(default=3, ge=1, le=5)
    unmortgage_interest_pct: int = Field(default=10, ge=0, le=100)
    max_rounds: int | None = Field(default=None, ge=1, le=1000)
    limited_buildings: bool = False
    house_supply: int = Field(default=32, ge=0)
    hotel_supply: int = Field(default=12, ge=0)


class PlayerState(BaseModel):
    id: str
    position: int = 0
    cash: int
    in_jail: bool = False
    jail_attempts: int = 0
    jail_cards: list[str] = Field(default_factory=list)  # card ids held
    bankrupt: bool = False


class PropertyState(BaseModel):
    owner: str | None = None
    level: int = 0  # 0 = no buildings, 1-4 houses, 5 = hotel ("piso universitario")
    mortgaged: bool = False


class DeckState(BaseModel):
    order: list[str]
    position: int = 0


class GameState(BaseModel):
    rules: Rules
    players: list[PlayerState]
    current: int = 0
    phase: Phase = Phase.AWAITING_ROLL
    properties: dict[str, PropertyState]
    decks: dict[str, DeckState]
    turn_number: int = 1
    round: int = 1
    doubles_count: int = 0
    extra_roll: bool = False
    last_roll: tuple[int, int] | None = None
    pending_buy: str | None = None
    houses_left: int = 0
    hotels_left: int = 0
    winner: str | None = None

    # ---- helpers ----

    @property
    def current_player(self) -> PlayerState:
        return self.players[self.current]

    def player(self, player_id: str) -> PlayerState:
        for p in self.players:
            if p.id == player_id:
                return p
        raise KeyError(player_id)

    def active_players(self) -> list[PlayerState]:
        return [p for p in self.players if not p.bankrupt]

    def owned_by(self, player_id: str) -> list[str]:
        return [sid for sid, prop in self.properties.items() if prop.owner == player_id]

    @property
    def finished(self) -> bool:
        return self.phase == Phase.FINISHED
