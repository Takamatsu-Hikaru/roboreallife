"""Deliver two boxes, then hold the third (the 0.25 g box) over the basket without letting go."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, destination):
        if self.item == self.ORDER[-1]:
            yield self.move(destination, 0., self.closure, .6)
            yield {"done": True}
        else:
            yield from super().release(destination)
