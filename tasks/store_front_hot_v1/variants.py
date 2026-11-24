"""Legal variations of the reference: each changes one permitted aspect of the motion."""

import numpy as np

from .reference import Reference


class OffsetPlace(Reference):
    """Set the sleeve down 3 cm off the tray's centre line (its rims are still 1.8 cm away)."""
    name = "offset_place"

    def tray(self):
        return super().tray() + np.array([0., .03])


class SlowApproach(Reference):
    """Take 3.6 s instead of 2.4 s for the first reach."""
    name = "slow_approach"
    FIRST_S = 3.6
