"""Take the wrong bottle out of lane 4, stand it in the free stock slot, then restock lane 4."""

import numpy as np

from rrl.subjects.scripted import Noop  # noqa: F401
from tasks.store_restock_v1.reference import Reference as _Base

SLOT_DEPTH = .04           # lane 4 is full: the freed slot is right at the loading end


class Reference(_Base):
    name = "reference"

    def free_slot(self):
        r, d = self.env.scene["restock"], self.env.data
        taken = [d.body(n).xpos[0] for n in self.env.task.half_extents if n.startswith("stock_")]
        return next(x for x in r["stock_xs_m"] if all(abs(x - t) > .05 for t in taken))

    def sequence(self):
        r, item, lane_x = self.plan()
        yield from self.unstow(r["misplaced"], lane_x)
        yield from self.shelve(self.free_slot())
        yield from self.fetch(item)
        yield from self.stow(lane_x, SLOT_DEPTH)
        yield {"duration_s": self.SETTLE_S}


class SkipReturn(Reference):
    """Restocks without taking the wrong bottle out: the lane is full, the bottle cannot go in."""
    name = "skip_return"

    def sequence(self):
        r, item, lane_x = self.plan()
        yield from self.fetch(item)
        yield from self.stow(lane_x, SLOT_DEPTH)


class ReturnToLane(Reference):
    """Moves the wrong bottle into lane 5 instead of back to the stock shelf, then restocks."""
    name = "return_to_lane"

    def sequence(self):
        r, item, lane_x = self.plan()
        yield from self.unstow(r["misplaced"], lane_x)
        yield from self.stow(self.lane_x(5))
        yield from self.fetch(item)
        yield from self.stow(lane_x, SLOT_DEPTH)
