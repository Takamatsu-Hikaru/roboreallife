"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Set the mint bottle down 2 cm deeper in its slot (3.3 cm of slack along the slot)."""
    name = "offset_place"
    PLACE_OFFSET = (.02, 0.)


class SlowApproach(Reference):
    """Take 3.6 s instead of 2.4 s for the first reach."""
    name = "slow_approach"
    FIRST_S = 3.6
