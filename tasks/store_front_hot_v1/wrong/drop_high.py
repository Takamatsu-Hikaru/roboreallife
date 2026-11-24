"""Let go of the sleeve 6 cm over the tray instead of setting it down."""

from ..reference import Reference


class DropHigh(Reference):
    name = "drop_high"
    RELEASE_GAP = .06
