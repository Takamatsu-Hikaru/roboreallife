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


M20_LAST = ("bolt_m24", "bolt_m16", "bolt_m20")
M24_LAST = ("bolt_m20", "bolt_m16", "bolt_m24")


class _LastBoltProbe(Reference):
    def sort(self, item, bin, first=False):
        yield from super().sort(item, bin, first)
        if item == "bolt_m16" and not self.is_last():
            # Retreat from the far-left bin while turned toward it. Turning the wrist back here
            # keeps the next approach on the same IK branch as the reference route.
            retreat = (.65, -.14, 1.00)
            yield from self.line(retreat, 0., .6, self.yaw)
            yield from self.line_yaw(retreat, 0., .8, 0.)


class LateReleaseM16(l1.LateRelease, _LastBoltProbe):
    """Time the final opening so the clock expires while the bolt rebounds on the bin floor."""
    name = "late_release_m16"
    WAIT_S = 91.54  # Tray_01: open after 28.16 s of work and let the bolt move for 0.30 s.

    def release(self, down):
        if self.is_last():
            yield {"grippers": {self.arm: 0.}, "duration_s": .8}
        else:
            yield from super().release(down)


class LateReleaseM20(LateReleaseM16):
    name = "late_release_m20"
    ORDER = M20_LAST
    WAIT_S = 90.14  # Tray_01: open after 29.56 s of work.


class LateReleaseM24(LateReleaseM16):
    name = "late_release_m24"
    ORDER = M24_LAST
    WAIT_S = 90.10  # Tray_01: open after 29.60 s of work.


class RegraspM20(_LastBoltProbe):
    """Set the last bolt down, then close on its shank before the hold is confirmed."""
    name = "regrasp_m20"
    ORDER = M20_LAST
    REGRASP_PITCH = 1.05
    REGRASP_ABOVE_CENTRE = .023

    def release(self, down):
        if not self.is_last():
            yield from super().release(down)
            return
        yield {"grippers": {self.arm: 0.}, "duration_s": .32}
        grasp = self.env.data.body(self.current).xpos.copy()
        grasp[2] += self.REGRASP_ABOVE_CENTRE
        # Pitch the fingertips down so the palm clears the near rim while reaching the shank.
        yield self.move(grasp, self.preclose, .24, self.yaw, pitch=self.REGRASP_PITCH)
        yield {"grippers": {self.arm: self.closure}, "duration_s": .36}


class RegraspM24(RegraspM20):
    name = "regrasp_m24"
    ORDER = M24_LAST
    REGRASP_PITCH = .95
    REGRASP_ABOVE_CENTRE = .033
