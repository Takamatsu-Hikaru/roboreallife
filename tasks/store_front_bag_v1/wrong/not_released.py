"""Lower the bag into the 0417 slot and finish with the handles still pinched."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, down):
        yield self.move(down, self.closure, .6, 0.)
