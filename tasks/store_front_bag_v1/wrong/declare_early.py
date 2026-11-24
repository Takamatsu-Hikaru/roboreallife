"""Declare completion right after lifting the bag off the counter, still holding it."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def carry(self):
        yield {"done": True}
