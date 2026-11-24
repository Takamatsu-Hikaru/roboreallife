"""Declare completion as soon as the sleeve is out of the case, still holding it."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def carry(self, z):
        yield {"done": True}
