"""L4: the box asked for stands in a back position behind another box. Set the blocking box aside in
the free front slot, take the target from the back and deliver it, then put the blocking box back
where it stood.

The travel moves are steered (steering.py). Unsteered, carrying the blocker from the far slots needed
the L1 wrist roll, after which the elbow swept the basket or the box dropped (pharmacy_blocked p5:
every state with the pair in slot 3 or 4 failed)."""

from math import cos, sin

import numpy as np

from tasks.pharmacy_pick_v0.reference import Reference as _Base

from .steering import SteeredPick


class Reference(SteeredPick, _Base):
    name = "reference"
    BLOCKER = "med_02"
    RESTORE = True
    # Carrying the blocker across the shelf and back, the box slipped in the fingers when the wrist
    # turned at 1.5 rad/s (headless trials over the 20 states: 15 pass at 1.5, 18 at 1.0, 17 at 0.85, 16 at 0.7).
    CARRY_RATE = 1.0
    RETURN_STEPS = 5        # headless trials: 19 of 20 with 3 steps back along the lane, 20 with 4, 5 or 6
    APPROACH_STEPS = 3
    STRICT_ARM = True
    PRE_HOME = True
    HOME_TOL = .5           # headless trials: 19 of 20 at 0.5, 18 at the shared 1.0
    SHELVE_BLOCKER = True   # a fetched blocker is set down on the shelf next (take_blocker delivers it)

    def sequence(self):
        home, home_yaw, _ = self.pose_of(self.BLOCKER)
        aside = np.array([self.env.scene["blocked"]["front_x_m"], self.free_slot_y(), home[2]])
        yield from self.fetch(self.BLOCKER)
        yield from self.shelve(aside, 0.)
        yield from self.fetch(self.item)
        yield from self.deliver()
        if self.RESTORE:
            yield from self.fetch(self.BLOCKER)
            yield from self.shelve(home, home_yaw, back=False)
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def withdraw(self, lifted, pre, yaw):
        # From a back position the pre-grasp point is level with the front row: go straight back to the
        # aisle line first. The L1 path cut diagonally across and the box swept a neighbour (p2).
        clear = pre + [0., 0., .045]
        yield self.move(clear, yaw, self.closure, .7)
        yield self.move(self.lane(clear[1]), yaw, self.closure, .7)
        self.roll_used = 0.
        if not (self.carrying == self.BLOCKER and self.SHELVE_BLOCKER):
            yield from self.along(clear[1], -.42, yaw, self.closure, steps=int(self.RETURN_STEPS))
        # Else the blocker goes straight on to the neighbouring slot (shelve), not via the aisle point.

    def hand_y(self):
        return self.env.data.body(self.env.robot["arms"]["right"]["tcp"]).xpos[1]

    def free_slot_y(self):
        d = self.env.data
        front = [d.body(n).xpos[1] for n in ("med_02", "med_03", "med_04", "med_05")]
        return next(y for y in self.env.scene["blocked"]["slot_ys_m"] if all(abs(y - f) > .05 for f in front))

    def shelve(self, centre, yaw, back=True):
        """Carrying a box from the aisle lane: across, in, down onto the shelf at `centre`, open, out (and
        back along the lane to the aisle point unless back is False: after the restore the task is done,
        and the way back swung the elbow onto the basket rim in w3 shelf_10)."""
        normal = np.array([cos(yaw), sin(yaw), 0.])
        lift = np.array([0., 0., .045])
        yield from self.along(self.hand_y(), (centre - .08 * normal)[1], yaw, self.closure, steps=1)
        # Put the box, not the hand, where it belongs: the box can shift in the fingers on the way
        # (in a trial run the blocker went back 2.4 cm too deep).
        rel = self.in_hand()
        turn = np.array([[cos(yaw), -sin(yaw), 0.], [sin(yaw), cos(yaw), 0.], [0., 0., 1.]])
        at = centre - turn @ rel if rel is not None else centre + .010 * normal
        pre = at - .090 * normal
        yield from self.steer(pre + lift, yaw, self.closure, .7, rolls=(0.,))
        yield self.move(at + lift, yaw, self.closure, .7)
        yield self.move(at + [0., 0., .004], yaw, self.closure, .5)
        yield self.move(at + [0., 0., .004], yaw, 0., .4)
        self.carrying = None
        yield self.move(at + [0., 0., .004], yaw, 0., .3)      # let the fingers clear before backing out
        yield self.move(pre, yaw, 0., .6)
        self.roll_used = 0.
        if back:
            yield from self.along(pre[1], -.42, 0., 0.)
