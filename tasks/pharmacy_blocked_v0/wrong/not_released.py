"""Hold the target over the basket and declare, never letting go (blocker not restored either)."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"
    RESTORE = False

    def release(self, destination):
        yield self.move(destination, 0., self.closure, .6)
        yield {"done": True}
