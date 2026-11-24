"""Declare completion right after lifting, with the tote still in both hands over the AMR."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def turn(self):
        yield {"done": True}
