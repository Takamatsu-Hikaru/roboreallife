"""Reach the basket and finish with fingers still closed. released must be false."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, destination):
        yield self.move(destination, 0., self.closure, .6)
