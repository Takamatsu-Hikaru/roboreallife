"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Set the bag down 2 cm off the slot's centre line (it still clears both lips by 1.3 cm)."""
    name = "offset_place"
    PLACE_OFFSET = (0., .02)


class SlowApproach(Reference):
    """Take 3.6 s instead of 2.4 s for the first reach to the bag."""
    name = "slow_approach"
    FIRST_S = 3.6
