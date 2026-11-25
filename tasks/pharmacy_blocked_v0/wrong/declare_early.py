"""Set the blocker aside, then declare done as soon as the target is lifted out of its back position."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def withdraw(self, lifted, pre, yaw):
        if self.carrying == self.item:
            yield {"done": True}
        else:
            yield from super().withdraw(lifted, pre, yaw)
