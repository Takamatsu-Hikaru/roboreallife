"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Let go 1.8 cm off the bin centre, further in and to the right (the bolt still clears the walls). 3 cm to the side
    (a1) put the open fingers on the side wall's rim and the bolt came back up with them."""
    name = "offset_place"
    DROP_OFFSET = (.015, -.01)


class SlowApproach(Reference):
    """Take 2 s instead of 1 s for the first move out of the tucked pose."""
    name = "slow_approach"
    FIRST_S = 2.0
