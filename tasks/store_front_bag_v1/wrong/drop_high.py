"""Let go of the bag 8 cm over the slot's tray instead of setting it down."""

from ..reference import Reference


class DropHigh(Reference):
    name = "drop_high"
    RELEASE_GAP = .08
