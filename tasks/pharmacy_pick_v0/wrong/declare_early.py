"""Declare completion immediately after lifting, while still holding the target."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"

    def withdraw(self, lifted, pre, yaw):
        yield {"done": True}
