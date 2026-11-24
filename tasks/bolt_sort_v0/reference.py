"""Privileged poses in, ordinary right-arm end-effector actions out: sort one bolt into its bin.

The steps are split into methods (fetch, lift, carry, release) so the harder bolt tasks, the legal
variants and the adversarial probes can change one step and keep the rest. With the L1 settings
(no bin yaw, no grasp floor) the action sequence is the one of the original single-method script.
"""

from math import ceil

import numpy as np

from rrl.subjects.cartesian import CartesianScript

WAYPOINT = [.40, -.45, 1.00]     # central waypoint out of the tucked start pose (the IK is local)


class Reference(CartesianScript):
    name = "reference"
    item = "bolt_m20"
    bin = "bin_m20"
    closure = 1.0          # pads reach the 20 mm shank at ~94% closure; command fully closed so the servo squeezes at its force cap
    preclose = .55         # ~68 mm opening: clears the shank and the bolts 100 mm away
    FIRST_S = 1.0          # the first move out of the tucked pose
    DROP_OFFSET = (0., 0.)  # release point relative to the bin centre (x, y)
    APPROACH_RISE = .10     # come down onto the pre-grasp point from this far above it
    # Lowest TCP height over the tray rim. The gripper base hangs 34 mm under the TCP and 53+ mm behind
    # it, right over the tray's front wall: a short bolt (M16x60, M20x60) gripped at 60% of its height
    # would put it 6 mm into the wall (tools/path_check). None: L1 as built (M20 grip 1.5 mm clear).
    GRASP_OVER_RIM = None
    BIN_YAW = {}            # hand yaw (rad) over a bin: the right hand reaches the far-left bin turned toward it
    GRASP_YAW = 0.          # hand yaw (rad) while reaching for and lifting a bolt
    YAW_STEP = .15          # largest yaw change per action (rad)
    yaw = 0.                # last commanded hand yaw

    def sequence(self):
        yield from self.sort(self.item, self.bin, first=True)
        yield {"done": True}

    def sort(self, item, bin, first=False):
        """Fetch one bolt from where it stands and drop it into `bin`."""
        yield from self.fetch(item, first)
        yield from self.lift()
        down = yield from self.carry(bin)
        yield from self.release(down)

    def grasp_point(self, item):
        """Pads close on the shank at 60% of the bolt height, on the bolt axis (the palm is 53 mm back)."""
        half_z = self.env.task.half_extents[item][2]
        centre = self.env.data.body(item).xpos.copy()
        bottom = centre[2] - half_z
        z = bottom + 1.2 * half_z
        if self.GRASP_OVER_RIM is not None:
            z = min(max(z, self.env.scene["sort"]["tray_rim_z_m"] + self.GRASP_OVER_RIM), bottom + 2 * half_z - .004)
        return np.array([centre[0], centre[1], z]), bottom

    def line_yaw(self, xyz, grip, duration, yaw):
        """Straight line from the last commanded TCP, the hand yaw turning evenly from the last commanded
        yaw to `yaw` (no turn: exactly CartesianScript.line)."""
        start_yaw = self.yaw
        self.yaw = yaw
        if yaw == start_yaw:
            yield from self.line(xyz, grip, duration, yaw)
            return
        start, end = np.asarray(self.tcp, dtype=float), np.asarray(xyz, dtype=float)
        n = max(1, ceil(np.linalg.norm(end - start) / self.step_m), ceil(abs(yaw - start_yaw) / self.YAW_STEP))
        weights = np.ones(n)
        if n > 2:
            weights[[0, -1]] = 2.
        period = self.env.scene["control_period_s"]
        for k in range(1, n + 1):
            ticks = max(1, ceil(round(duration * weights[k - 1] / weights.sum() / period, 9)))
            yield self.move(start + (end - start) * k / n, grip, round(ticks * period, 6),
                            start_yaw + (yaw - start_yaw) * k / n)

    def fetch(self, item, first=True):
        grasp, self.bottom = self.grasp_point(item)
        self.grasp, self.current = grasp, item
        yaw = self.GRASP_YAW
        behind = grasp - .09 * np.array([np.cos(yaw), np.sin(yaw), 0.])     # 9 cm back along the hand
        if first:
            # Leave the tucked start pose through a central waypoint (the IK is local).
            self.yaw = 0.
            yield self.move(WAYPOINT, self.preclose, self.FIRST_S)
        yield from self.line_yaw(behind + [0., 0., self.APPROACH_RISE], self.preclose, 1.0, yaw)
        yield from self.line(behind, self.preclose, .7, yaw)
        yield from self.line(grasp, self.preclose, .8, yaw)
        yield self.move(grasp, self.preclose, .2, yaw)
        yield self.move(grasp, self.closure, .6, yaw)

    def carry_height(self):
        s = self.env.scene["sort"]
        return s["bin_rim_z_m"] + (self.grasp[2] - self.bottom) + .03

    def lift(self):
        # Lift the bolt clear of the tray rim and the other bolts, then cross to the bin.
        grasp = self.grasp
        self.high = self.carry_height()
        yield from self.line(grasp + [0., 0., .03], self.closure, .5, self.yaw)
        yield from self.line([grasp[0] - .03, grasp[1], self.high], self.closure, .8, self.yaw)

    def carry(self, bin):
        s = self.env.scene["sort"]
        high = self.high
        bin_y = s["bins_y_m"][bin]
        yaw = self.BIN_YAW.get(bin, 0.)
        # In front of the bins; x 0.58 cannot hold this height in front of the body.
        yield from self.line_yaw([s["bin_x_m"] - .06, bin_y + self.DROP_OFFSET[1], high], self.closure, 1.4, yaw)
        over = np.array([s["bin_x_m"] + self.DROP_OFFSET[0], bin_y + self.DROP_OFFSET[1], high])
        yield from self.line(over, self.closure, .5, yaw)
        down = over - [0., 0., .04]
        yield from self.line(down, self.closure, .5, yaw)
        return down

    def release(self, down):
        yield self.move(down, self.preclose, .4, self.yaw)
        yield from self.line(down + [0., 0., .06], self.preclose, .4, self.yaw)
        yield from self.line(down + [-.07, 0., .06], self.preclose, .5, self.yaw)
