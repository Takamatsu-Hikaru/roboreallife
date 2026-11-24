"""Privileged poses in, ordinary right-arm end-effector actions out.

The take-out bag stands sideways on the counter (0.22 m along X, its 0.095 m gusset along Y) with its
twisted paper handles pinched together on top (22 mm thick, 100 mm long, 75 mm high). The right hand,
level and pointing away from the clerk, comes down over the handles with its fingers open on either
side, pinches them 3 cm in from their near end (close over the bag's centre of mass), lifts the bag over
the rack's 2 cm lips, carries it to the 0417 slot, lowers it onto the tray, opens and rises off.

History: r1-r5 closed a level hand on the bag body near one end; the centre of mass sat 6 cm past the
pads, the bag pivoted as soon as it was lifted and slid out on the way. r7 pinched the handles from
above with the hand pitched 80 deg: at the handle height (1.2 m, shoulders 1.15 m) that pose is out of
reach (tools/reach_dual --pitch 80). A level hand reaches every handle position at x >= 0.66.
"""

from math import atan2, cos, pi, sin

import numpy as np

from rrl.subjects.cartesian import CartesianScript


class Reference(CartesianScript):
    name = "reference"
    arm = "right"
    closure = .95            # 22 mm handle pair
    HANDLE_LEN = .10         # along the bag's width (assets/build/store_front.py HANDLE)
    PAD_IN = .03             # pads 2 cm short of the centre of mass. At the handles' middle (f2) the open
                             # hand knocked the bag on the way in and the pinch held worse (1/10); 3 cm in,
                             # the bag swings ~20 deg about the pads while carried (f1), so carry higher
                             # and slower.
    PAD_DOWN = .03           # TCP this far below the top of the handles
    ABOVE = .05              # pre-grasp clearance over the handles
    FIRST_S = 2.4            # the first reach
    LIFT = .09               # bag base over the counter while carrying, measured and corrected after the
                             # lift (the rack lips top out at 3.2 cm; loaded, the hand sags ~2 cm)
    TRAY = .012              # the rack's base tray top above the counter
    RELEASE_GAP = .004       # bag base over the tray when the hand opens
    CODE = "0417"
    PLACE_OFFSET = (0., 0.)  # bag centre relative to the slot centre
    SETTLE_S = 1.0

    def bag(self):
        body = self.env.data.body(self.env.task.target)
        return body.xpos.copy(), atan2(body.xmat[3], body.xmat[0])

    def pinch(self, centre_xy, yaw, z):
        """TCP over the handles' +Y end half (+Y faces the clerk when the bag stands at yaw ~ 90 deg)."""
        end = np.array([-sin(yaw), cos(yaw)])
        return np.array([*(np.asarray(centre_xy) + (self.HANDLE_LEN / 2 - self.PAD_IN) * end), z])

    def slot(self):
        c = self.env.scene["counter"]
        return np.array(c["pickup_xy_m"][c["pickup_codes"].index(self.CODE)]) + self.PLACE_OFFSET

    def sequence(self):
        self.top = self.env.scene["counter"]["top_m"]
        centre, yaw = self.bag()
        self.half_h = self.env.task.half_extents[self.env.task.target][2]   # origin: bounding-box centre
        self.rise = self.half_h - self.PAD_DOWN                              # TCP above the origin
        hand_yaw = yaw - pi / 2                # pointing along the bag's -Y; fingers close along its X
        grasp = self.pinch(centre[:2], yaw, centre[2] + self.rise)
        yield self.move(grasp + [0., 0., self.ABOVE], 0., self.FIRST_S, hand_yaw)
        yield from self.line(grasp, 0., .6, hand_yaw)
        yield self.move(grasp, self.closure, .6, hand_yaw)
        self.carry_z = self.top + self.LIFT + self.half_h + self.rise
        yield from self.line([*grasp[:2], self.carry_z], self.closure, .8, hand_yaw)
        # Measure the lifted bag and raise the hand by whatever it sags (f3 counter_10: 1.8 cm, then a
        # corner clipped the 0415/0417 lip and knocked the bag out of the pinch).
        base = self.env.data.body(self.env.task.target).xpos[2] - self.half_h - self.top
        self.carry_z += self.LIFT - base
        yield self.move([*grasp[:2], self.carry_z], self.closure, .4, hand_yaw)
        self.hand_yaw = hand_yaw
        yield from self.carry()
        down = self.pinch(self.slot(), pi / 2, self.top + self.TRAY + self.RELEASE_GAP + self.half_h + self.rise)
        yield from self.line(down, self.closure, .8, 0.)
        # The loaded hand sits ~2 cm below its target and the bag hangs a little off to the side (h1
        # counter_10: 1.4 cm in y, its footprint 0.1 mm past the slot edge at release): measure the bag
        # and correct height and position (twice).
        for _ in range(2):
            bag = self.env.data.body(self.env.task.target).xpos
            gap = bag[2] - self.half_h - self.top - self.TRAY
            down = down + [*(self.slot() - bag[:2]), self.RELEASE_GAP - gap]
            yield self.move(down, self.closure, .4, 0.)
        yield from self.release(down)
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def carry(self, duration=3.0):
        """Straight to over the slot, turning the bag square to the rack gradually on the way (turned
        in one step, the 8 deg wrist snap shook the bag out of the pinch, f4 counter_10)."""
        start, end = np.asarray(self.tcp, dtype=float), self.pinch(self.slot(), pi / 2, self.carry_z)
        n = max(2, int(np.ceil(np.linalg.norm(end - start) / self.step_m)))
        period = self.env.scene["control_period_s"]
        step_s = round(max(1, round(duration / n / period)) * period, 6)
        for k in range(1, n + 1):
            s = (1 - cos(pi * k / n)) / 2               # ease in and out
            yield self.move(start + (end - start) * s, self.closure, step_s, self.hand_yaw * (1 - s))

    def release(self, down):
        yield self.move(down, 0., .5, 0.)
        yield from self.line(down + [0., 0., self.ABOVE + .03], 0., .6, 0.)
        yield from self.line(down + [-.10, 0., self.ABOVE + .03], 0., .6, 0.)
