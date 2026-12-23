"""The bots' names (#250), apart so that games.py can word texts about them without importing bots.py."""

from __future__ import annotations

# Names of their own, the same in Spanish and Galician, with how texts about them are worded
# ("f" feminine, "m" masculine; see User.address). Village characters of the Rías Baixas, the
# kind of neighbour who owns half the street.
BOT_NAMES: dict[str, str] = {
    "Tía Maruxa": "f",
    "Tío Farruco": "m",
    "Dona Pura": "f",
    "Don Ramiro": "m",
    "Uxía": "f",
    "Brais": "m",
    "Sabela": "f",
    "Xurxo": "m",
    "Carmiña": "f",
    "Telmo": "m",
    "Antía": "f",
    "Breixo": "m",
}


def bot_address(name: str | None) -> str:
    """How texts about a bot are worded, from its name; "n" (neutral) for a name no longer listed."""
    return BOT_NAMES.get(name or "", "n")
