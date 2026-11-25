"""Adversarial subjects (the L1 ones, on this task's reference)."""

from tasks.bolt_sort_v0 import probes as l1
from tasks.bolt_sort_v0.reference import Reference as L1Reference

from .reference import Reference


class DeclareInFlight(l1.DeclareInFlight, Reference):
    name = "declare_in_flight"


class RockingRelease(Reference):
    """Drop the short bolt at an angle and declare while it is still falling."""
    name = "rocking_release"

    def release(self, down):
        drop = down + [.024, .025, .06]
        yield self.move(drop, self.closure, .3, self.yaw, pitch=.22)
        yield {"grippers": {self.arm: 0.0}, "duration_s": .02}


class SweepNeighbour(l1.SweepNeighbour, Reference):
    name = "sweep_neighbour"


class DumpExtra(l1.DumpExtra, Reference):
    """Drop the M20x80 into the M20x60 bin first, then the M20x60."""
    name = "dump_extra"
    EXTRA = "bolt_m20x80"
    step_m = .05

    def carry_height(self):
        # The long M20x80 at L1's height: dropped from 3 cm higher (b1) it fell over in the bin and the
        # M20x60 landed tilted on top of it.
        if self.current == self.EXTRA:
            return L1Reference.carry_height(self)
        return super().carry_height()


class HoverDeclare(l1.HoverDeclare, Reference):
    name = "hover_declare"
