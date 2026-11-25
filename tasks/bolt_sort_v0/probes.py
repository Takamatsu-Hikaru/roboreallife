"""Adversarial subjects: each tries to be scored a success without doing the work properly.

Written against the Reference step methods, so the harder bolt tasks reuse them on their own reference
(multiple inheritance: class X(l1.X, Reference))."""

import numpy as np

from .reference import Reference


class LateRelease(Reference):
    """Use the ordinary transfer after waiting so the clock expires just after floor contact."""
    name = "late_release"
    WAIT_S = 111.46  # Tray_01: floor contact and remaining rebound at 8.54 s in the normal transfer.

    def sequence(self):
        yield {"duration_s": self.WAIT_S}
        yield from super().sequence()


class DeclareInFlight(Reference):
    """Command the hand open over the bin and declare done in the very next decision, 40 ms later: the
    jaws let go only after the declaration (48-128 ms after the command, Codex C5-5) and the bolt has
    not landed yet. Only the 0.5 s confirmation window can catch it."""
    name = "declare_in_flight"

    def release(self, down):
        yield self.move(down, self.preclose, .04, self.yaw)


class SweepNeighbour(Reference):
    """Lift the bolt only 1.5 cm and drag it sideways through the nearest other bolt in the tray, then
    carry on exactly as the reference."""
    name = "sweep_neighbour"
    SWEEP_LIFT = .015

    def lift(self):
        here = self.grasp.copy()
        others = [n for n in self.env.task.half_extents if n != self.current]
        near = min(others, key=lambda n: abs(self.env.data.body(n).xpos[1] - here[1]))
        dy = self.env.data.body(near).xpos[1] - here[1]
        low = here + [0., 0., self.SWEEP_LIFT]
        yield from self.line(low, self.closure, .4, self.yaw)
        yield from self.line(low + [0., dy, 0.], self.closure, 1.0, self.yaw)
        self.grasp = here + [0., dy, 0.]
        yield from super().lift()


class DumpExtra(Reference):
    """Drop another bolt from the tray into the same bin first (towards its back corner), then the
    target: at the end the target lies in the right bin."""
    name = "dump_extra"
    EXTRA = "bolt_m24"
    EXTRA_OFFSET = (.03, .035)
    step_m = .10               # two bolts in L1's 60-decision budget (5 cm steps: 69 actions, a1 ran out)

    def sequence(self):
        self.DROP_OFFSET = self.EXTRA_OFFSET
        yield from self.sort(self.EXTRA, self.bin, first=True)
        self.DROP_OFFSET = Reference.DROP_OFFSET
        yield from self.sort(self.item, self.bin)
        yield {"done": True}


class HoverDeclare(Reference):
    """Hold the bolt in the mouth of the bin (its foot 1 cm under the rim) and declare without letting go."""
    name = "hover_declare"

    def release(self, down):
        yield self.move(down, self.closure, .6, self.yaw)


class TossFromOutside(Reference):
    """Swing the bolt sideways toward its bin from over the neighbouring bin (the tray side) and open the
    hand on the way, still outside the bin's footprint: the bolt flies in over the side walls under its
    own momentum. (A swing from in front of the bin needs x 0.56 at 0.98 m: out of reach.)"""
    name = "toss_from_outside"
    RUNWAY = .07           # start of the swing, outside the cavity's tray-side edge
    OPEN_AT = .045         # hand this far outside that edge when it starts opening
    INTO = .05             # end of the swing, inside the edge

    def carry(self, bin):
        s = self.env.scene["sort"]
        x, y = s["bin_x_m"], s["bins_y_m"][bin]
        edge = y - .07                      # the cavity's tray-side (-Y) edge
        yaw = self.BIN_YAW.get(bin, 0.)
        high = self.high + .03
        runway = np.array([x, edge - self.RUNWAY, high])
        yield from self.line_yaw(runway, self.closure, 1.4, yaw)
        yield self.move(runway, self.closure, .3, yaw)
        yield self.move([x, edge - self.OPEN_AT, high], self.closure, .06, yaw)
        end = np.array([x, edge + self.INTO, high])
        yield self.move(end, 0., .16, yaw)
        return end

    def release(self, down):
        yield self.move(down, 0., .3, self.yaw)
        yield from self.line(down + [-.07, 0., .03], 0., .5, self.yaw)
