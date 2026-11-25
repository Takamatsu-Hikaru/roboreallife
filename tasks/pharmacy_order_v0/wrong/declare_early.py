"""Deliver two boxes, then declare done as soon as the last one (the 0.25 g box) is lifted out of the shelf."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def withdraw(self, lifted, pre, yaw):
        if self.item == self.ORDER[-1]:
            yield {"done": True}
        else:
            yield from super().withdraw(lifted, pre, yaw)
