"""Declared wrong solutions for store_restock_v1. Each fails for the reasons listed in task.yaml."""

import numpy as np

from rrl.subjects.scripted import Noop  # noqa: F401  (stay still: the bottle stays on the shelf)
from ..reference import FACE_LANES, Reference


class WrongItem(Reference):
    """Restock the neighbouring stock bottle (another drink) into the right lane."""
    name = "wrong_item"

    def plan(self):
        r, item, lane_x = super().plan()
        stock = [n for n in self.env.task.half_extents if n.startswith("stock_") and n != item]
        here = self.env.data.body(item).xpos
        other = min(stock, key=lambda n: np.linalg.norm(self.env.data.body(n).xpos - here))
        self.item = other
        return r, other, lane_x


class WrongLane(Reference):
    """The right bottle into lane 5, next to the requested lane 4."""
    name = "wrong_lane"
    lane = 5


class NotReleased(Reference):
    """Carry the bottle into the lane and stop with the fingers still closed."""
    name = "not_released"

    def release(self, down, standby):
        yield self.move(down, self.closure, .6, FACE_LANES)


class LaidDown(Reference):
    """Release, then knock the bottle over with the hand while it starts sliding down the lane."""
    name = "laid_down"

    def release(self, down, standby):
        yield self.move(down + [0., .01, .06], self.preclose, .1, FACE_LANES)
        yield from self.line(down + [0., -.14, .07], self.preclose, .2, FACE_LANES)
        yield from self.line(down + [0., -.18, .05], self.preclose, .3, FACE_LANES)
        yield from self.line(down + [0., .06, .10], self.preclose, .6, FACE_LANES)
