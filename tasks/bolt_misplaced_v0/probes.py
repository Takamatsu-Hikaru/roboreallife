"""Adversarial subjects (the L1 tricks on this task's reference, plus the M16 bin's own)."""

import numpy as np

from tasks.bolt_sort_v0 import probes as l1

from .reference import Reference


class DeclareInFlight(l1.DeclareInFlight, Reference):
    name = "declare_in_flight"


class HoverDeclare(l1.HoverDeclare, Reference):
    name = "hover_declare"


class KnockNeighbour(Reference):
    """Lift the M20 only 1.5 cm and drag it sideways into the place of the M16 beside it, then 6 cm back
    through the back-row M16 on that side, then carry on as the reference: the M20 still ends in its bin.
    (Back only, a1 moved that M16 1.9 cm; sideways only, a2 moved the front one 1.7 cm.)"""
    name = "knock_neighbour"

    def lift(self):
        here = self.grasp.copy()
        shift = np.array([0., self.env.data.body("bolt_m16_a").xpos[1] - here[1], 0.])
        low = here + [0., 0., .015]
        yield from self.line(low, self.closure, .4, self.yaw)
        yield from self.line(low + shift, self.closure, .8, self.yaw)
        shift = shift + [.06, 0., 0.]
        yield from self.line(low + shift, self.closure, .8, self.yaw)
        self.grasp = here + shift
        yield from super().lift()


class ExtraM16(Reference):
    """Move the M16 beside the stray into the M20 bin first (towards its back corner), then the M20."""
    name = "extra_m16"
    EXTRA = "bolt_m16_a"

    def sequence(self):
        self.DROP_OFFSET = (.03, .035)
        yield from self.sort(self.EXTRA, self.bin, first=True)
        self.DROP_OFFSET = Reference.DROP_OFFSET
        yield from self.sort(self.item, self.bin)
        yield {"done": True}
