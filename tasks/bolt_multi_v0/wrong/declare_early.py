"""Declare done after the first bolt (the M24) is in its bin."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def declare_after(self, item):
        return item == self.ORDER[0]
