"""Deliver the box that stands in front (the blocker) instead of the one asked for."""

from ..reference import Reference


class TakeBlocker(Reference):
    name = "take_blocker"

    SHELVE_BLOCKER = False

    def sequence(self):
        yield from self.fetch(self.BLOCKER)
        yield from self.deliver()
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}
