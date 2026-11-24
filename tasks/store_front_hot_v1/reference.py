"""Privileged poses in, ordinary left-arm end-effector actions out.

Three look-alike fried-chicken sleeves stand on the hot case's lower tier; the spicy one moves between
the three spots across the states. The left hand, level and pointing into the case's open clerk side,
closes on the spicy sleeve's 0.10 m width just inside its near face, 8 cm above its base (the gripper's
palm housing reaches 6.6 cm below the TCP, so a lower grip would put the palm into the tier), lifts it
a little, draws it straight out of the case and sets it down in the tray in front of the case.
"""

from math import atan2, cos, pi, sin

import numpy as np

from rrl.subjects.cartesian import CartesianScript


class Reference(CartesianScript):
    name = "reference"
    arm = "left"
    closure = .40            # 100 mm wide sleeve: first contact near 0.29
    GRIP_UP = .08            # TCP above the sleeve's base
    PAD_IN = .006            # TCP inside the near face (the palm housing starts 7 mm behind the TCP)
    LIFT = .025              # off the tier before drawing out
    OUT_X = .50              # TCP x once the sleeve has left the case (open side at x 0.56)
    TRAY_FLOOR = .004        # tray floor top above the counter
    RELEASE_GAP = .004       # sleeve base over the tray floor when the hand opens
    FIRST_S = 2.4
    SETTLE_S = 1.0
    PICK = None              # another sleeve's name (wrong solutions); default: the task's target

    def sleeve(self, name):
        body = self.env.data.body(name)
        return body.xpos.copy(), atan2(body.xmat[3], body.xmat[0])

    def tray(self):
        return np.array(self.env.scene["counter"]["snack_tray_xy_m"])

    def sequence(self):
        self.top = self.env.scene["counter"]["top_m"]
        name = self.PICK or self.env.task.target
        centre, yaw = self.sleeve(name)
        self.hx, _, self.hz = self.env.task.half_extents[name]
        forward = np.array([cos(yaw), sin(yaw), 0.])
        grasp = centre - (self.hx - self.PAD_IN) * forward
        grasp[2] = centre[2] - self.hz + self.GRIP_UP
        out = np.array([self.OUT_X, grasp[1], grasp[2]])
        yield self.move(out, 0., self.FIRST_S, yaw)
        yield from self.line(grasp, 0., .8, yaw)
        yield self.move(grasp, self.closure, .6, yaw)
        up = grasp + [0., 0., self.LIFT]
        yield from self.line(up, self.closure, .5, yaw)
        yield from self.line([self.OUT_X, up[1], up[2]], self.closure, 1.0, yaw)
        self.yaw = yaw
        yield from self.carry(up[2])
        tx, ty = self.tray()
        down = np.array([tx - self.hx + self.PAD_IN, ty,
                         self.top + self.TRAY_FLOOR + self.RELEASE_GAP + self.GRIP_UP])
        yield from self.line(down, self.closure, .8, 0.)
        # Measure the sleeve and correct the hand's sag (twice).
        for _ in range(2):
            gap = self.env.data.body(name).xpos[2] - self.hz - self.top - self.TRAY_FLOOR
            down = down + [0., 0., self.RELEASE_GAP - gap]
            yield self.move(down, self.closure, .4, 0.)
        yield from self.release(down)
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def carry(self, z):
        """In front of the case to over the tray, squaring the sleeve up on the way."""
        tx, ty = self.tray()
        start = np.asarray(self.tcp, dtype=float)
        end = np.array([tx - self.hx + self.PAD_IN, ty, z])
        n = max(2, int(np.ceil(np.linalg.norm(end - start) / self.step_m)))
        period = self.env.scene["control_period_s"]
        step_s = round(max(1, round(1.2 / n / period)) * period, 6)
        for k in range(1, n + 1):
            s = (1 - cos(pi * k / n)) / 2
            yield self.move(start + (end - start) * s, self.closure, step_s, self.yaw * (1 - s))

    def release(self, down):
        yield self.move(down, 0., .5, 0.)
        yield from self.line(down - [.08, 0., 0.], 0., .6, 0.)
        yield from self.line(down + [-.08, 0., .08], 0., .5, 0.)
