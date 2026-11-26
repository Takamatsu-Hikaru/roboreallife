"""Legal variations of the reference: each changes one permitted aspect of the motion."""

import numpy as np

from .reference import Reference


class OffsetPlace(Reference):
    """Set the box down 1 cm further from the robot on the free half of the mat (the box's 12 cm fits the
    16 cm mat with 2 cm to spare at each end, so 1 cm stays wholly on the mat)."""
    name = "offset_place"

    def target(self):
        return super().target() + np.array([.01, 0.])


class SlowApproach(Reference):
    """Take 4.2 s instead of 3.0 s for the first reach."""
    name = "slow_approach"
    FIRST_S = Reference.FIRST_S + 1.2
