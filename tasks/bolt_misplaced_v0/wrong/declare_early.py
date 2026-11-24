"""Declare done as soon as the M20 is lifted out of the M16 bin, still holding it."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def carry(self, bin):
        yield {"done": True}
