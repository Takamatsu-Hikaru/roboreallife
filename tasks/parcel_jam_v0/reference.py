"""L4: an exception parcel (torn label) sits crooked in the induction frame. Take it out first and put
it into the red exception tray on the far half of the infeed table, then induct the 4417 carton as in L1.

The exception parcel is grasped like a carton (along its long axis, 90 mm across), pulled back over the
open side of the belt, lifted beside the belt (high poses in front of the body are out of reach), carried
3 cm over the waiting carton to the tray, turning the hand square to the tray on the way (with the hand
still turned 18-26 degrees the far tray pose was out of reach), levelled (it hangs nose-down in the
fingers), and lowered into it; the hand opens with the parcel's measured base 2 cm over the tray floor
and rises. Then the L1 motion from the central waypoint.

The exception parcel is always turned one way (+18 to +26 degrees): turned the other way, the approach
from the aisle made the local IK swing the elbow over (joint jumps of 2.6-4.3 rad in tools/path_check).
"""

from math import atan2

import numpy as np

from tasks.parcel_induct_v0.reference import Reference as _Base


class Reference(_Base):
    name = "reference"
    item = "parcel_01"
    # Exception parcel base over the tray floor when the hand opens, measured after levelling it. Unlevelled
    # (P1 baseline p1b0) it hung 5-9 degrees nose-down and let go 0.2-5.5 cm over the floor: too close to the
    # 10 degree set-down limit that jam_set_down now applies.
    JAM_GAP = .02
    LEVEL_JAM = True
    TARGET_FIRST_S = .6     # the target pick starts at the central waypoint already
    # The exception parcel is longer (0.20 m) and its centre of mass sits further ahead of the fingers:
    # with the carton grip (closure 0.43) it slipped out in 4 of 10 starts while being pulled off the belt.
    JAM_BITE = .04          # deeper would put the palm plate against its rear face
    JAM_CLOSURE = .62

    def sequence(self):
        self.r = self.env.scene["induct"]
        yield from self.clear_jam()
        yield from self.to_waypoint()
        yield from self.pick(self.item, self.TARGET_FIRST_S)
        yield from self.carry()
        yield from self.place()
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def grab_jam(self):
        r = self.r
        jam = r["jam"]
        half = np.asarray(self.env.task.half_extents[jam])
        body = self.env.data.body(jam)
        centre = body.xpos.copy()
        yaw = atan2(body.xmat[3], body.xmat[0])
        normal = np.array([np.cos(yaw), np.sin(yaw), 0.])
        self.jam_half, self.jam_yaw, self.jam_normal = half, yaw, normal
        grasp = centre - (half[0] - self.JAM_BITE) * normal + [0., 0., .02]
        behind = grasp - .05 * normal
        aisle = r["aisle_x_m"] + .03
        grip = self.JAM_CLOSURE
        yield self.move([.40, -.45, 1.00], self.preclose, self.FIRST_S)
        yield from self.line([aisle, -.45, .95], self.preclose, .8, 0.)
        yield from self.line(behind + [0., 0., .06], self.preclose, 1.0, yaw)
        yield from self.line(behind, self.preclose, .5, yaw)
        yield from self.line(grasp, self.preclose, .6, yaw)
        yield self.move(grasp, self.preclose, .2, yaw)
        yield self.move(grasp, grip, .6, yaw)
        yield from self.line(grasp + [0., 0., .03], grip, .5, yaw)
        # Back out over the open (near) side of the belt, still low: the base clears the side rail.
        yield from self.line([aisle, grasp[1], grasp[2] + .06], grip, 1.0, yaw)
        self.jam_high = r["table_stock_top_m"] + half[2] + .05

    def clear_jam(self):
        yield from self.grab_jam()
        yield from self.carry_jam()
        yield from self.lower_jam()
        yield from self.let_go_jam()

    def carry_jam(self):
        r = self.r
        half, yaw = self.jam_half, self.jam_yaw
        grip = self.JAM_CLOSURE
        yield from self.line([r["aisle_x_m"] + .03, -.45, self.jam_high], grip, 1.0, yaw)
        # Square to the tray (hand yaw 0) by the time the parcel is over it.
        over = np.array(r["tray_centre_m"]) - [half[0] - self.JAM_BITE, 0.]
        yield from self.line_turning([*over, self.jam_high], grip, 2.2, yaw, 0.)

    def lower_jam(self):
        """Level the parcel over the tray, measure where its base really is, lower it to JAM_GAP over the floor."""
        r = self.r
        jam, grip = r["jam"], self.JAM_CLOSURE
        self.jam_pitch = 0.
        if self.LEVEL_JAM:
            yield {"duration_s": .3}
            x_axis_z = self.env.data.body(jam).xmat[6]
            self.jam_pitch = float(np.clip(np.arcsin(np.clip(x_axis_z, -1., 1.)), -.35, .35))
            yield self.move(self.tcp, grip, .4, 0., pitch=self.jam_pitch)
            yield {"duration_s": .3}
        base = self.env.data.body(jam).xpos[2] - self.jam_half[2]
        self.jam_down = np.array([*self.tcp[:2], r["tray_floor_m"] + self.JAM_GAP + self.tcp[2] - base])
        yield from self.line(self.jam_down, grip, .8, 0., pitch=self.jam_pitch)

    def let_go_jam(self):
        yield self.move(self.jam_down, 0., .4, 0., pitch=self.jam_pitch)
        yield from self.line(self.jam_down + [0., 0., .08], 0., .5, 0., pitch=self.jam_pitch)

    def regrasp_jam(self):
        """Take the exception parcel again where it lies in the tray (used by wrong solutions and probes):
        the same grip as off the belt, 1 cm higher, so the open fingers pass above the tray walls."""
        yield {"duration_s": .3}
        body = self.env.data.body(self.r["jam"])
        yaw = atan2(body.xmat[3], body.xmat[0])
        normal = np.array([np.cos(yaw), np.sin(yaw), 0.])
        grasp = body.xpos.copy() - (self.jam_half[0] - self.JAM_BITE) * normal + [0., 0., .03]
        yield from self.line(grasp + [0., 0., .06], self.preclose, .6, yaw)
        yield from self.line(grasp, self.preclose, .5, yaw)
        yield self.move(grasp, self.JAM_CLOSURE, .6, yaw)
        self.jam_regrasp_yaw = yaw

    def line_turning(self, xyz, grip, duration, yaw0, yaw1):
        """line() with the hand yaw changing evenly from yaw0 to yaw1 along the way."""
        start, end = np.asarray(self.tcp, dtype=float), np.asarray(xyz, dtype=float)
        n = max(1, int(np.ceil(np.linalg.norm(end - start) / self.step_m)))
        period = self.env.scene["control_period_s"]
        ticks = max(1, int(np.ceil(round(duration / n / period, 9))))
        for k in range(1, n + 1):
            yield self.move(start + (end - start) * k / n, grip, round(ticks * period, 6), yaw0 + (yaw1 - yaw0) * k / n)

    def to_waypoint(self):
        yield from self.line([.40, -.45, 1.00], self.preclose, 1.2, 0.)
