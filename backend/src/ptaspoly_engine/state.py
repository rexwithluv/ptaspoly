"""Serializable game state."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Phase(StrEnum):
    AWAITING_ROLL = "awaiting_roll"
    IN_JAIL = "in_jail"
    AWAITING_BUY = "awaiting_buy"
    MANAGE = "manage"
    RAISING_FUNDS = "raising_funds"  # the active player owes money and chooses what to sell
    STREETLIGHTS = "streetlights"  # optional rule: about to go bankrupt, the player picks a streetlight
    PRAYER = "prayer"  # optional rule: about to go bankrupt, the player may confess and pray
    FINISHED = "finished"


HOTEL_LEVEL = 5


# Bump when a release changes how games are played (money, board, rules). Games keep the
# version they were created with; see "Partidas en curso y actualizaciones" in docs/DESIGN.md.
RULES_VERSION = 1


class Rules(BaseModel):
    """Per-game settings that affect the rules engine.

    Saved inside every game. A field added later must default to the behaviour games had
    before it existed, so loading an older game never changes how it plays; new games get
    the new behaviour explicitly (tests/compat/test_saved_games.py guards this).
    """

    rules_version: int = 1
    starting_cash: int = Field(default=1500, ge=100, le=100_000)
    salary: int = Field(default=200, ge=0, le=10_000)
    jail_fine: int = Field(default=50, ge=0, le=10_000)
    max_jail_attempts: int = Field(default=3, ge=1, le=5)
    unmortgage_interest_pct: int = Field(default=10, ge=0, le=100)
    max_rounds: int | None = Field(default=None, ge=1, le=1000)
    limited_buildings: bool = False
    house_supply: int = Field(default=32, ge=0)
    hotel_supply: int = Field(default=12, ge=0)
    # phase 2
    auction_mode: Literal["off", "sealed"] = "sealed"
    auction_min_bid: int = Field(default=10, ge=1, le=10_000)
    mortgaged_transfer_interest: bool = True  # receiving a mortgaged property costs its interest
    off_turn_management: bool = True  # build / sell / (un)mortgage when it is not your turn
    manual_debts: bool = True  # the active player chooses what to sell when short of money
    # «Noche de farolas»: once per game, a debt that would bankrupt you sends you to pick one of
    # three streetlights instead (two clients pay it, one gives you a beating)
    streetlights: bool = False
    # with it, you may also go out to the streetlights once, on your turn, without being broke: the fair
    # client pays the salary, a beating leaves you at 0 (and, rarely, robbed: everything mortgaged)
    streetlights_anytime: bool = False
    # «Perdón divino»: once per game, a debt that would bankrupt you lets you confess and pray;
    # while you pray the others keep playing, and if God listens the money turns up (the bank pays it)
    divine_pardon: bool = False
    # with only two left in the game, God answers at once: otherwise the other one plays turn after
    # turn alone (off for games saved before it existed)
    prayer_at_once_for_two: bool = False
    # a trade gives something from each side: with nothing on one side it is a gift, not a trade
    # (off for games saved before it existed, which allowed gifts)
    two_sided_trades: bool = False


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


class AuctionState(BaseModel):
    square: str
    min_bid: int
    opened_by: str | None = None
    turn: int = 0


class DebtState(BaseModel):
    amount: int
    creditor: str | None = None
    reason: str
    square: str | None = None


class PrayerState(BaseModel):
    """«Perdón divino»: someone who could not pay is confessing, praying or waiting to pay."""

    player: str
    debt: DebtState
    questions: list[str]  # the three situations of the confession (ids, texts live in the clients)
    answers: list[Literal["good", "bad"]] = Field(default_factory=list)
    # offered: confessing (their turn) · praying: skipped until God answers · unanswered: the
    # debt is charged again at the start of their next turn
    status: Literal["offered", "praying", "unanswered"] = "offered"
    idol: str | None = None  # who they pray to, on the boards with idols (engine.IDOLS)
    until: str | None = None  # when God answers (ISO time, set by the server, not by the engine)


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
    auctions: dict[str, AuctionState] = Field(default_factory=dict)
    auction_seq: int = 0
    debt: DebtState | None = None
    # players who already had their «Noche de farolas» (once per player and game)
    streetlights_used: list[str] = Field(default_factory=list)
    # a night out by choice (no debt): the phase to go back to once the streetlight is picked
    streetlights_return: Phase | None = None
    # «Perdón divino»: who already prayed (once per player and game) and the prayer under way
    prayers_used: list[str] = Field(default_factory=list)
    prayer: PrayerState | None = None
    # who has a drink in hand (Board.encounter): their next rent is half, and the drink is gone
    drinks: list[str] = Field(default_factory=list)

    # ---- helpers ----

    @property
    def current_player(self) -> PlayerState:
        return self.players[self.current]

    def player(self, player_id: str) -> PlayerState:
        for p in self.players:
            if p.id == player_id:
                return p
        raise KeyError(player_id)

    def auctioned_squares(self) -> set[str]:
        return {a.square for a in self.auctions.values()}

    def active_players(self) -> list[PlayerState]:
        return [p for p in self.players if not p.bankrupt]

    def owned_by(self, player_id: str) -> list[str]:
        return [sid for sid, prop in self.properties.items() if prop.owner == player_id]

    @property
    def finished(self) -> bool:
        return self.phase == Phase.FINISHED
