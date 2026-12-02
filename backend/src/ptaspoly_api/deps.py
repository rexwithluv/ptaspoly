from ptaspoly_engine import Dice, SecureDice

_dice = SecureDice()


def get_dice() -> Dice:
    """Overridden in tests with deterministic dice."""
    return _dice
