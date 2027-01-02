"""Board and card configuration models.

These models describe a *board template* (loaded from YAML). A copy of the
template is stored inside each game when it is created, so editing the YAML
never alters games that are already running.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

LocalizedText = dict[str, str]
"""Text keyed by locale code, e.g. ``{"es": "Salida", "gl": "Saída"}``."""


class SquareType(StrEnum):
    GO = "go"
    STREET = "street"
    TRANSIT = "transit"
    UTILITY = "utility"
    TAX = "tax"
    CHANCE = "chance"
    COMMUNITY = "community"
    JAIL = "jail"
    FREE = "free"
    GO_TO_JAIL = "go_to_jail"


OWNABLE_TYPES = {SquareType.STREET, SquareType.TRANSIT, SquareType.UTILITY}


class ColorGroup(BaseModel):
    id: str
    name: LocalizedText
    color: str
    build_cost: int = Field(gt=0)


class Square(BaseModel):
    id: str
    type: SquareType
    name: LocalizedText
    group: str | None = None
    price: int | None = Field(default=None, gt=0)
    # street: [base, 1 house, 2, 3, 4, hotel]; transit: rent by number owned
    rents: list[int] | None = None
    # utility: dice multiplier by number owned
    multipliers: list[int] | None = None
    amount: int | None = None  # tax
    icon: str | None = None  # optional icon name (see frontend/src/lib/icons)
    short: LocalizedText | None = None  # optional short name for small screens

    @property
    def ownable(self) -> bool:
        return self.type in OWNABLE_TYPES

    @property
    def mortgage_value(self) -> int:
        return (self.price or 0) // 2

    @model_validator(mode="after")
    def _check_fields(self) -> Square:
        t = self.type
        if t in OWNABLE_TYPES and self.price is None:
            raise ValueError(f"square {self.id}: ownable squares need a price")
        if t == SquareType.STREET:
            if not self.group:
                raise ValueError(f"square {self.id}: streets need a group")
            if not self.rents or len(self.rents) != 6:
                raise ValueError(f"square {self.id}: streets need 6 rents (base, 1-4 houses, hotel)")
        if t == SquareType.TRANSIT and not self.rents:
            raise ValueError(f"square {self.id}: transit squares need rents")
        if t == SquareType.UTILITY and not self.multipliers:
            raise ValueError(f"square {self.id}: utilities need multipliers")
        if t == SquareType.TAX and not self.amount:
            raise ValueError(f"square {self.id}: tax squares need an amount")
        if self.rents and any(b < a for a, b in zip(self.rents, self.rents[1:], strict=False)):
            raise ValueError(f"square {self.id}: rents must not decrease")
        return self


# ----- cards -------------------------------------------------------------


class MoveTo(BaseModel):
    type: Literal["move_to"]
    target: str  # square id
    collect_salary: bool = True


class MoveBy(BaseModel):
    type: Literal["move_by"]
    steps: int


class MoveToNearest(BaseModel):
    type: Literal["move_to_nearest"]
    square_type: Literal["transit", "utility"]
    # rent multiplier applied if owned by someone else (transit) or dice multiplier (utility)
    rent_multiplier: int = 1
    dice_multiplier: int | None = None


class Collect(BaseModel):
    type: Literal["collect"]
    amount: int = Field(gt=0)


class Pay(BaseModel):
    type: Literal["pay"]
    amount: int = Field(gt=0)


class PayEach(BaseModel):
    type: Literal["pay_each"]
    amount: int = Field(gt=0)


class CollectEach(BaseModel):
    type: Literal["collect_each"]
    amount: int = Field(gt=0)


class GoToJail(BaseModel):
    type: Literal["go_to_jail"]


class GetOutCard(BaseModel):
    type: Literal["get_out_card"]


class Repairs(BaseModel):
    type: Literal["repairs"]
    per_house: int = Field(ge=0)
    per_hotel: int = Field(ge=0)


CardEffect = Annotated[
    MoveTo | MoveBy | MoveToNearest | Collect | Pay | PayEach | CollectEach | GoToJail | GetOutCard | Repairs,
    Field(discriminator="type"),
]


class Card(BaseModel):
    id: str
    text: LocalizedText
    # a second way of saying the same card; the app picks one by the number of the play. No rule depends on it
    alt: LocalizedText | None = None
    effect: CardEffect


class Deck(BaseModel):
    id: Literal["chance", "community"]
    name: LocalizedText
    cards: list[Card] = Field(min_length=1)


# ----- jails (#294) ------------------------------------------------------


class JailSquare(BaseModel):
    icon: str
    short: LocalizedText
    name: LocalizedText


class JailCards(BaseModel):
    go_to_jail: LocalizedText
    get_out_card: LocalizedText


# who a board is for (#23): everyone, a little spicy, or adults only
Tone = Literal["all", "spicy", "adult"]


class Jail(BaseModel):
    """Another jail to play with: how its two corners and its cards look. The rules are the same."""

    name: LocalizedText
    tone: Tone | None = None
    help: LocalizedText
    jail: JailSquare
    go_to_jail: JailSquare
    cards: dict[Literal["chance", "community"], JailCards]


# ----- board -------------------------------------------------------------


class EncounterTip(BaseModel):
    amount: int = Field(gt=0)
    weight: int = Field(gt=0)


class Encounter(BaseModel):
    """Somebody you may run into on your way out of jail, with a tip from the bank and maybe a drink."""

    one_in: int = Field(gt=0)
    tips: list[EncounterTip] = Field(min_length=1)
    drink_one_in: int = Field(gt=0)  # of the encounters: half the next rent


class Starts(BaseModel):
    """What «Nueva partida» has ticked when you choose this board. Only a start: whoever creates the
    game changes it, and the API does not apply it by itself."""

    jail: str | None = None  # one of config/jails.yaml; None is the board's own
    divine_pardon: bool = False
    streetlights: bool = False


class Board(BaseModel):
    id: str
    version: int = 1
    name: LocalizedText
    # how the app talks on this board (#109): "usc" says «revisión» instead of «Cruising»; copies saved
    # by games before this existed load as "default"
    voice: str = "default"
    # the picture in the middle of the little boards (games list, choosing a board): an icon of the
    # app's sprite. Optional; copies saved by games before this existed take the current board's
    emblem: str | None = None
    # the jail chosen for this game (#294), one of config/jails.yaml; None is the board's own. Only its
    # name, pictures and words change: no rule depends on it
    jail: str | None = None
    # who it is for, with its own jail (#23); services/tone.py puts it together with the game's jail
    # and rules. Copies saved by games before this existed take the current board's
    tone: Tone | None = None
    # a surprise on the way out of jail, only on the boards that have one. The API does not send it
    encounter: Encounter | None = None
    starts: Starts = Field(default_factory=Starts)
    groups: list[ColorGroup]
    squares: list[Square]
    decks: dict[str, Deck] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate(self) -> Board:
        ids = [s.id for s in self.squares]
        if len(set(ids)) != len(ids):
            raise ValueError("square ids must be unique")
        if self.squares[0].type != SquareType.GO:
            raise ValueError("the first square must be of type 'go'")
        for required in (SquareType.JAIL,):
            if sum(1 for s in self.squares if s.type == required) != 1:
                raise ValueError(f"the board needs exactly one '{required}' square")
        group_ids = {g.id for g in self.groups}
        for s in self.squares:
            if s.group and s.group not in group_ids:
                raise ValueError(f"square {s.id}: unknown group {s.group}")
        for g in self.groups:
            if not any(s.group == g.id for s in self.squares):
                raise ValueError(f"group {g.id} has no streets")
        for deck_id in ("chance", "community"):
            if any(s.type == deck_id for s in self.squares) and deck_id not in self.decks:
                raise ValueError(f"the board uses '{deck_id}' squares but has no '{deck_id}' deck")
        for deck in self.decks.values():
            for card in deck.cards:
                if isinstance(card.effect, MoveTo) and card.effect.target not in ids:
                    raise ValueError(f"card {card.id}: unknown target square {card.effect.target}")
        return self

    # -- lookup helpers (not cached: the board is small) --

    @property
    def size(self) -> int:
        return len(self.squares)

    def index_of(self, square_id: str) -> int:
        for i, s in enumerate(self.squares):
            if s.id == square_id:
                return i
        raise KeyError(square_id)

    def square(self, square_id: str) -> Square:
        return self.squares[self.index_of(square_id)]

    def group(self, group_id: str) -> ColorGroup:
        return next(g for g in self.groups if g.id == group_id)

    def group_streets(self, group_id: str) -> list[Square]:
        return [s for s in self.squares if s.group == group_id]

    @property
    def jail_index(self) -> int:
        return next(i for i, s in enumerate(self.squares) if s.type == SquareType.JAIL)

    def ownable_squares(self) -> list[Square]:
        return [s for s in self.squares if s.ownable]
