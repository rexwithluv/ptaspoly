"""Dice sources. The server uses a cryptographically secure RNG; tests use fixed sequences."""

from __future__ import annotations

import random
import secrets
from collections.abc import Iterable
from typing import Protocol


class Dice(Protocol):
    def roll(self) -> tuple[int, int]: ...

    def shuffle(self, items: list[str]) -> list[str]: ...


class SecureDice:
    def __init__(self) -> None:
        self._rng = secrets.SystemRandom()

    def roll(self) -> tuple[int, int]:
        return self._rng.randint(1, 6), self._rng.randint(1, 6)

    def shuffle(self, items: list[str]) -> list[str]:
        items = list(items)
        self._rng.shuffle(items)
        return items


class SeededDice:
    """Deterministic dice for simulations."""

    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)

    def roll(self) -> tuple[int, int]:
        return self._rng.randint(1, 6), self._rng.randint(1, 6)

    def shuffle(self, items: list[str]) -> list[str]:
        items = list(items)
        self._rng.shuffle(items)
        return items


class FixedDice:
    """Returns pre-programmed rolls; shuffling is a no-op. Raises when exhausted."""

    def __init__(self, rolls: Iterable[tuple[int, int]]) -> None:
        self._rolls = list(rolls)

    def push(self, *rolls: tuple[int, int]) -> None:
        self._rolls.extend(rolls)

    def roll(self) -> tuple[int, int]:
        if not self._rolls:
            raise AssertionError("FixedDice ran out of rolls")
        return self._rolls.pop(0)

    def shuffle(self, items: list[str]) -> list[str]:
        return list(items)
