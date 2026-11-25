"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Set the carton down 4 cm downstream of the frame centre (it still clears the frame edge by 7 cm)."""
    name = "offset_place"
    PLACE_OFFSET = (0., .04)


class SlowApproach(Reference):
    """Take 2 s instead of 1 s for the first reach out of the tucked pose."""
    name = "slow_approach"
    FIRST_S = 2.0
