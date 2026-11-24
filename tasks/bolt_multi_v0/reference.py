"""L3: sort all three bolts of the tray, each into the bin with its own label. Same per-bolt motion as
L1 (tasks/bolt_sort_v0/reference.py), one bolt after another: M24, M20, then the M16 (the task's target)
into the far-left bin, which the right hand reaches turned 45 degrees toward it. With the M16 first,
the trips after it started from another arm posture and the M20 carry needed a 3 rad joint jump
(tools/path_check)."""

from math import radians

import numpy as np

from tasks.bolt_sort_v0.reference import Reference as _L1


class Reference(_L1):
    name = "reference"
    item = "bolt_m16"
    bin = "bin_m16"
    ORDER = ("bolt_m24", "bolt_m20", "bolt_m16")
    BINS = {"bolt_m16": "bin_m16", "bolt_m20": "bin_m20", "bolt_m24": "bin_m24"}
    # The M16 bin is the far-left one: with a level hand pointing ahead the right arm cannot reach over it
    # (sequential IK fails at x 0.60-0.66, z 0.93-0.97); turned 45 degrees toward it every step solves.
    BIN_YAW = {"bin_m16": radians(45)}
    # Back from a bin to the next bolt through this point (staying out at x 0.62, a little lower). Straight
    # from the bin the local IK failed on 6 of 10 states; via (0.55, -0.40, 1.00) it passed the kinematic
    # check but failed in physics at x 0.60, y -0.25..-0.29 (a3: two rejected actions on every state);
    # of five routes tried with tools/path_check over all ten states only this one had no failure or jump.
    VIA = [.62, -.42, .97]
    step_m = .08            # longer straight segments: three bolts took 110 of the 120 decisions at 5 cm

    def sequence(self):
        for i, item in enumerate(self.ORDER):
            yield from self.sort(item, self.BINS[item], first=i == 0)
            if self.declare_after(item):
                break
            if i < len(self.ORDER) - 1:
                yield from self.line_yaw(self.VIA, 0., .8, 0.)
        yield {"done": True}

    def release(self, down):
        # Open fully and wait before leaving: opened to 0.55 the thin M16 stayed pinched against a finger
        # and the withdrawal dragged it over (a3: 4 of 10 lay outside the bin's footprint).
        yield self.move(down, 0., .4, self.yaw)
        yield self.move(down, 0., .2, self.yaw)
        yield from self.line(down + [0., 0., .06], 0., .4, self.yaw)
        yield from self.line(down + [-.07, 0., .06], 0., .5, self.yaw)

    def carry(self, bin):
        # Turn the hand toward the far-left bin before crossing to it, standing over the tray (no nearer
        # than y -0.55 to the right edge): turning on the way, 6 of 10 states needed a 2-6 rad joint jump
        # near the bin; turning in place at y -0.69 the IK failed (tools/path_check).
        yaw = self.BIN_YAW.get(bin, 0.)
        if yaw:
            start = np.array([self.tcp[0], max(self.tcp[1], -.55), self.high])
            yield from self.line_yaw(start, self.closure, .5, 0.)
            yield from self.line_yaw(start, self.closure, .8, yaw)
        return (yield from super().carry(bin))

    def declare_after(self, item):
        return False

    def is_last(self):
        return self.current == self.ORDER[-1]
