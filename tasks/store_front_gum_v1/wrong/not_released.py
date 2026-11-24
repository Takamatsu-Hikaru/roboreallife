"""Stock all three but finish with the jaws still closed on the last (mint) bottle."""

from ..reference import DOWN, Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, down, last):
        if last:
            yield self.move(down, self.closure, .5, 0., pitch=DOWN)
        else:
            yield from super().release(down, last)
