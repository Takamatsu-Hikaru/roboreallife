"""Open beside the cart. The released target must remain outside the basket."""

from ..reference import Reference


class DropOutside(Reference):
    name = "drop_outside"

    def destination(self):
        return super().destination() + [.24, 0., 0.]
