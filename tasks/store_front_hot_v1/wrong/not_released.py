"""Set the sleeve in the tray and finish with the jaws still closed on it."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, down):
        yield self.move(down, self.closure, .6, 0.)
