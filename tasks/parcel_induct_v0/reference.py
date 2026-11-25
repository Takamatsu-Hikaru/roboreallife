"""Privileged poses in, ordinary right-arm end-effector actions out: induct one parcel.

The steps are methods (pick, carry, place, release) so the harder parcel tasks, the legal variants and
the adversarial probes can change one step. With the class defaults the actions are exactly those of
the original single-method reference.
"""

from math import atan2, cos, sin

import mujoco
import numpy as np

from rrl.subjects.cartesian import CartesianScript


class Reference(CartesianScript):
    name = "reference"
    item = "parcel_01"
    drop_y_offset = 0.
    # 90 mm cartons: bilateral contact near 37% closure on the 136 mm stroke, plus squeeze. 0.43 let the
    # carton slip 1.5-2 cm down in the fingers on the way and scrape the belt's side rail (one start in
    # ten missed the set-down); 0.56 and a 2 cm higher slide made 10/10 (runs/pc_l1_c56l).
    closure = .56
    preclose = .21        # ~110 mm opening: clears the carton and the neighbours on the table
    bite = .04            # TCP depth behind the parcel's rear face; the palm stays 13 mm clear
    FIRST_S = 1.0         # the first reach out of the tucked pose
    PLACE_OFFSET = (0., 0.)   # parcel centre relative to the frame centre (x, y)
    RELEASE_GAP = .010    # carton base over the belt when the hand opens
    SETTLE_S = 0.         # wait after releasing, before declaring done
    SLIDE_LIFT = .02      # extra height while sliding over the belt's open side into the frame
    HIGH_LIFT = 0.        # extra height while carrying the carton over the table
    LEVEL_ROLL = False    # also level the carton about its long axis before setting it down
    SETTLE_BEFORE_RELEASE = 0.   # wait at the set-down pose before opening (the loaded arm lags)
    REFINE_SET_DOWN = False      # after settling, measure the base again and correct the height once
    GRASP_DZ = .02        # TCP height over the carton's centre when grasping
    roll = 0.             # hand roll about its own pointing axis (radians); 0 for a level hand

    def move(self, xyz, grip, duration, yaw=0., joints=None, pitch=0.):
        action = super().move(xyz, grip, duration, yaw, joints, pitch)
        if self.roll:
            # Same pose, the hand turned about its own X (pointing) axis: world = yaw * pitch * roll.
            world = np.array([cos(yaw/2), 0., 0., sin(yaw/2)])
            for axis, angle in (((0., 1., 0.), pitch), ((1., 0., 0.), self.roll)):
                if angle:
                    turned = np.empty(4)
                    mujoco.mju_mulQuat(turned, world, np.array([cos(angle/2), *(np.array(axis) * sin(angle/2))]))
                    world = turned
            inverse = self.env.data.body(self.env.robot["base_body"]).xquat.copy()
            inverse[1:] *= -1
            quat = np.empty(4)
            mujoco.mju_mulQuat(quat, inverse, world)
            action["quat"] = quat.tolist()
        return action

    def sequence(self):
        self.r = self.env.scene["induct"]
        yield from self.pick(self.item, self.FIRST_S)
        yield from self.carry()
        yield from self.place()
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def pick(self, item, first_s):
        """Approach the parcel along its own long axis, close on it and rise until it clears the table."""
        r = self.r
        self.half = half = np.asarray(self.env.task.half_extents[item])
        body = self.env.data.body(item)
        centre = body.xpos.copy()
        # Approach along the parcel's own long axis: the layout turns it up to +-6 degrees.
        yaw = atan2(body.xmat[3], body.xmat[0])
        normal = np.array([np.cos(yaw), np.sin(yaw), 0.])
        # 20 mm above the centre keeps the wrist clear of the table top.
        grasp = centre - (half[0] - self.bite) * normal + [0., 0., self.GRASP_DZ]
        behind = grasp - .05 * normal
        # Leave the tucked start pose through a central waypoint (the IK is local).
        yield self.move([.40, -.45, 1.00], self.preclose, first_s)
        yield from self.line(behind + [0., 0., .08], self.preclose, 1.0, yaw)
        yield from self.line(behind, self.preclose, .7, yaw)
        yield from self.line(grasp, self.preclose, .8, yaw)
        yield self.move(grasp, self.preclose, .2, yaw)
        yield self.move(grasp, self.closure, .6, yaw)
        # Rise until the parcel clears the parcels still on the table.
        self.high = r["table_stock_top_m"] + half[2] + .05 + self.HIGH_LIFT
        # Keep the grasp yaw for the whole carry: twisting the wrist mid-air loosens a carton held by
        # the inner knuckles. A few degrees of yaw inside the frame is fine.
        self.yaw = yaw
        yield from self.line(grasp + [0., 0., .03], self.closure, .5, yaw)
        yield from self.line([grasp[0] - .02, grasp[1], self.high], self.closure, .8, yaw)

    def place_tcp(self):
        """TCP over the frame for the parcel's centre at the frame centre + PLACE_OFFSET (+ drop_y_offset)."""
        zone = np.array(self.r["zone_centre_m"]) + [self.PLACE_OFFSET[0], self.PLACE_OFFSET[1] + self.drop_y_offset]
        return np.array([zone[0] - (self.half[0] - self.bite), zone[1]])

    def carry(self):
        """Move beside the belt, descend there (high poses in front of the body are out of reach), then
        slide over the open side of the belt."""
        r = self.r
        low = r["belt_top_m"] + self.half[2] + .015 + .02 + self.SLIDE_LIFT
        yield from self.line([r["aisle_x_m"] + .03, -.45, self.high], self.closure, 1.8, self.yaw)
        yield from self.line([r["aisle_x_m"] + .03, -.45, low], self.closure, 1.0, self.yaw)
        yield from self.line([*self.place_tcp(), low], self.closure, 1.4, self.yaw)

    def place(self):
        # Let go with the carton's base RELEASE_GAP (1 cm) above the belt: pressing the carton onto the
        # belt while still gripped makes the fingers chatter and pivots the carton in the grip.
        # The carton does not sit where the nominal grasp says: it hangs 1-3.5 cm lower (it slips in the
        # fingers and the loaded arm sags) and pivots a few degrees nose-down (more when held upside
        # down). Over the frame, first turn the hand so the carton is level, then measure where its base
        # really is and descend by that.
        yield {"duration_s": .3}
        x_axis_z = self.env.data.body(self.item).xmat[6]
        self.place_pitch = float(np.clip(np.arcsin(np.clip(x_axis_z, -1., 1.)), -.35, .35))
        if self.LEVEL_ROLL:
            # The carton's up axis leaning sideways (across the hand) is undone by turning the hand
            # about its own pointing axis by the same angle.
            up = self.env.data.body(self.item).xmat[[2, 5, 8]]
            side = np.array([-np.sin(self.yaw), np.cos(self.yaw), 0.])
            self.roll += float(np.clip(np.arcsin(np.clip(up @ side, -1., 1.)), -.35, .35))
        yield self.move(self.tcp, self.closure, .4, self.yaw, pitch=self.place_pitch)
        yield {"duration_s": .3}
        base = self.env.data.body(self.item).xpos[2] - self.half[2]
        above_base = self.tcp[2] - base          # commanded TCP height over the carton's real base
        down = np.array([*self.tcp[:2], self.r["belt_top_m"] + self.RELEASE_GAP + above_base])
        yield from self.line(down, self.closure, .6, self.yaw, pitch=self.place_pitch)
        if self.SETTLE_BEFORE_RELEASE:
            yield {"duration_s": self.SETTLE_BEFORE_RELEASE}
        if self.REFINE_SET_DOWN:
            error = self.env.data.body(self.item).xpos[2] - self.half[2] - (self.r["belt_top_m"] + self.RELEASE_GAP)
            if abs(error) > .003:
                down = down - [0., 0., error]
                yield self.move(down, self.closure, .4, self.yaw, pitch=self.place_pitch)
                yield {"duration_s": .3}
        yield from self.release(down)

    FAST_OPEN = False     # open the hand in one control step (a drop), instead of over 0.4 s

    def release(self, down):
        pitch = getattr(self, "place_pitch", 0.)
        if self.FAST_OPEN:
            yield {"grippers": {"right": 0.}, "duration_s": .1}
        else:
            yield self.move(down, 0., .4, self.yaw, pitch=pitch)
        yield from self.line(down + [0., 0., .05], 0., .4, self.yaw, pitch=pitch)
        yield from self.line(down + [-.05, 0., .05], 0., .4, self.yaw, pitch=pitch)
