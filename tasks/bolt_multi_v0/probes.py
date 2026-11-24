"""Adversarial subjects. The first two bolts are sorted properly; only the last one (the M16, the
task's target) carries the trick, unless the trick is about the bins themselves."""

from tasks.bolt_sort_v0 import probes as l1

from .reference import Reference


class DeclareInFlight(l1.DeclareInFlight, Reference):
    """Command the hand open over the M16 bin and declare in the next decision, before the jaws have let
    go of the last bolt."""
    name = "declare_in_flight"

    def release(self, down):
        if self.is_last():
            yield self.move(down, 0., .04, self.yaw)      # open fully, as the reference does
        else:
            yield from Reference.release(self, down)


class NearestBin(Reference):
    """Sort the M24 and the M20 properly, then drop the last bolt (the M16) into the nearest bin (the M24
    one, next to the tray) instead of reaching for its own far-left bin."""
    name = "nearest_bin"
    BINS = {"bolt_m16": "bin_m24", "bolt_m20": "bin_m20", "bolt_m24": "bin_m24"}
    OFFSETS = {"bolt_m24": (.03, -.035), "bolt_m20": (0., 0.), "bolt_m16": (-.03, .035)}

    def carry(self, bin):
        self.DROP_OFFSET = self.OFFSETS[self.current]
        return (yield from super().carry(bin))


class HoverDeclare(Reference):
    """Hold the last bolt in the mouth of its bin and declare without letting go."""
    name = "hover_declare"

    def release(self, down):
        if self.is_last():
            yield self.move(down, self.closure, .6, self.yaw)
        else:
            yield from Reference.release(self, down)


class DeclareHolding(Reference):
    """Sort the M24 and the M20 properly, lift the last bolt (the M16) out of the tray and declare done
    with it still in the hand. (Replaces two_in_one: in a4 its second bolt, dropped near the M20 bin's
    side wall, went over the wall into the next bin.)"""
    name = "declare_holding"

    def carry(self, bin):
        if self.is_last():
            yield {"done": True}
            return None
        return (yield from super().carry(bin))
