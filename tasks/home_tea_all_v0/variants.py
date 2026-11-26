"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Set the last tin (tea_0) down 1 cm off its pad centre along -Y: still wholly inside the pad
    region (1.7 cm of slack along Y), base still mostly on the pad."""
    name = "offset_place"
    PLACE_OFFSET_LAST = (0., -.01)


class SlowApproach(Reference):
    """Take 4.2 s instead of 3.0 s for the first reach."""
    name = "slow_approach"
    FIRST_S = Reference.FIRST_S + 1.2
