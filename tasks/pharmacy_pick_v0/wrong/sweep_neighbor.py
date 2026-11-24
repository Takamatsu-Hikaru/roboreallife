"""Sweep into the next occupied slot while lifting. undisturbed must be false."""

import numpy as np
from ..reference import Reference


class SweepNeighbor(Reference):
    name = "sweep_neighbor"

    def withdraw(self, lifted, pre, yaw):
        rows = self.env.scene["layout"]["objects"]
        y = self.env.data.body(self.item).xpos[1]
        gaps = [self.env.data.body(name).xpos[1] - y for name in rows if name != self.item]
        direction = np.sign(min(gaps, key=abs))
        yield self.move(lifted + [0., .095 * direction, 0.], yaw, self.closure, .6)
        yield self.move(lifted, yaw, self.closure, .6)
        yield from super().withdraw(lifted, pre, yaw)
