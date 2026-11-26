"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Set the last tin (tea_0) down 1 cm towards -Y on its pad (the 56 mm tin has 17 mm of slack each way
    along Y inside its 9 cm slot). 1 cm towards the robot (-X) failed set_down_0 on the regenerated
    home_01 (tea_0 green, front centre; l4g); -Y, +Y and +X all passed home_01-03 (l4h)."""
    name = "offset_place"
    PLACE_OFFSET_LAST = (0., -.01)


class SlowApproach(Reference):
    """Take 4.2 s instead of 3.0 s for the first reach."""
    name = "slow_approach"
    FIRST_S = Reference.FIRST_S + 1.2
