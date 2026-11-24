"""Legal variations of the reference: each changes one permitted aspect of the motion."""

import numpy as np

from .reference import Reference


class OffsetPlace(Reference):
    """Set the tote down 4 cm further across the conveyor (still between the guide rails)."""
    name = "offset_place"

    def place_pose(self):
        centre, yaw = super().place_pose()
        return centre + np.array([.04, 0., 0.]), yaw


class SlowApproach(Reference):
    """Take 3 s instead of 2 s for the first reach to the tote."""
    name = "slow_approach"

    def move_arms(self, poses, grip, duration, yaw=0., pitch=0.):
        if getattr(self, "_first", True):
            self._first, duration = False, 3.0
        return super().move_arms(poses, grip, duration, yaw, pitch)
