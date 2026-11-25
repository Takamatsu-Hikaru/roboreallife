"""Clear the exception parcel, then let go of the 4417 carton 8 cm over the belt instead of setting it down."""

from ..reference import Reference


class DropHigh(Reference):
    name = "drop_high"
    RELEASE_GAP = .08
    FAST_OPEN = True
