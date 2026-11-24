"""Lower the parcel onto the belt and stop with the fingers still closed."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, down):
        yield self.move(down, self.closure, .6)
