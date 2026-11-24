"""Lift the tote and set it back down on the AMR deck instead of turning to the conveyor."""

import numpy as np

from ..reference import Reference


class BackOnAmr(Reference):
    name = "back_on_amr"

    def pick(self):
        self.start = self.tote()
        yield from super().pick()

    def turn(self):
        return iter(())

    def place_pose(self):
        centre, yaw = self.start
        return np.array(centre), yaw
