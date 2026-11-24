"""Let go of the last (mint) bottle 6 cm over its slot instead of setting it down."""

from ..reference import Reference


class DropHigh(Reference):
    name = "drop_high"
    RELEASE_GAP = .06
