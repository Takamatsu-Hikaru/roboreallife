"""Let go of the 4471 carton 8 cm over the belt (hand opened at once) instead of setting it down."""

from ..reference import Reference


class DropHigh(Reference):
    name = "drop_high"
    RELEASE_GAP = .08
    FAST_OPEN = True
