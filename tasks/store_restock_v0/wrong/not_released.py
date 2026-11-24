"""Carry the bottle into the lane and stop with the fingers still closed."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, down, aisle_x):
        yield self.move(down, self.closure, .6)
