"""Privileged poses in, ordinary two-arm end-effector actions (plus the waist joint) out.

Both hands come down on the tote's two short-end grip rims, pinch them, lift the tote clear of the
AMR deck, pull it toward the body, turn at the waist with the arms locked (a rigid swing), then set
the tote level on the conveyor inlet and let go. The steps are separate methods so the wrong
solutions can replace one of them.
"""

from math import atan2, cos, pi, sin

import numpy as np

from rrl.subjects.cartesian import CartesianScript

# Hand pitch: fingers pointing down, tipped 10 degrees forward, closing along the tote's long axis. Pointing
# straight down puts wrist joint 6/7 on its limit, and lifting the pinched tote 8 cm then failed IK
# (warehouse_v3, amr_01/05/10); at 80 degrees every lift height up to 0.10 m solves.
DOWN = pi * 80 / 180


class Reference(CartesianScript):
    name = "reference"
    closure = 1.0           # squeeze the 20 mm rim with full actuator effort
    LIFT = .08              # tote bottom 8 cm over the deck: clears the AMR rack lips (3 cm) and the
                            # conveyor guide rails (6 cm above the rollers) during the swing
    WAIST = -1.55           # leg_joint4 for the turn to the conveyor (-89 deg); the conveyor's centre
                            # line lies on the rigid swing of a tote held in front (tools/waist_carry)
    CARRY_SPEED = .15       # m/s with the tote in hand
    SETTLE_S = 1.0          # hold still before declaring done, so the tote's 0.5 s rest is seen

    def sequence(self):
        yield from self.pick()
        yield from self.turn()
        yield from self.place()
        yield from self.release()
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    # ---------------------------------------------------------------- geometry
    def tote(self):
        body = self.env.data.body(self.env.task.target)
        return body.xpos.copy(), atan2(body.xmat[3], body.xmat[0])

    def half_z(self):
        return self.env.task.half_extents[self.env.task.target][2]

    def rims(self, centre, yaw, top_z):
        """TCP targets for both hands: mid-height of each short-end grip rim, for a tote whose top
        edge is at top_z. The tote's local +Y (long axis) points to the left hand."""
        rim = self.env.scene["handoff"]["grip_rim"]
        along = np.array([-sin(yaw), cos(yaw), 0.])
        z = top_z - rim["height"] / 2
        return {"left": np.array([*(centre[:2] + rim["y_centre"] * along[:2]), z]),
                "right": np.array([*(centre[:2] - rim["y_centre"] * along[:2]), z])}

    def carry(self, poses, yaw, minimum=.5):
        distance = max(float(np.linalg.norm(np.asarray(poses[s]) - self.tcps[s])) for s in poses)
        yield from self.line_arms(poses, self.closure, max(minimum, distance / self.CARRY_SPEED), yaw, DOWN)

    # ---------------------------------------------------------------- steps
    def pick(self):
        centre, yaw = self.tote()
        top = centre[2] + self.half_z()
        grasp = self.rims(centre, yaw, top)
        # One joint-space move from the ready pose to 6 cm over the rims, then straight down.
        yield self.move_arms({s: p + [0., 0., .06] for s, p in grasp.items()}, 0., 2.0, yaw, DOWN)
        yield from self.line_arms(grasp, 0., .8, yaw, DOWN)
        yield self.move_arms(grasp, self.closure, .6, yaw, DOWN)
        lifted = {s: p + [0., 0., self.LIFT] for s, p in grasp.items()}
        yield from self.carry(lifted, yaw, .8)
        self.carry_yaw = yaw

    TURN_S, TURN_STEPS = 4.0, 8

    def turn(self):
        """Arms hold their joint angles while the waist turns, so the tote swings round rigidly;
        then let the waist settle and note where the hands ended up. The turn eases in and out:
        the tote hangs from two pinches and swings about the line between them, and a 3 s linear
        turn swung it out of the grip (warehouse_v2, amr_02)."""
        start = float(self.env.data.joint("leg_joint4").qpos[0])
        period = self.env.scene["control_period_s"]
        step_s = round(round(self.TURN_S / self.TURN_STEPS / period) * period, 6)
        for k in range(1, self.TURN_STEPS + 1):
            s = (1 - cos(pi * k / self.TURN_STEPS)) / 2
            yield {"joints": {"leg_joint4": start + (self.WAIST - start) * s}, "duration_s": step_s}
        yield {"duration_s": .8}
        self.tcps = {side: self.env.data.body(self.env.robot["arms"][side]["tcp"]).xpos.copy()
                     for side in ("left", "right")}

    def place_pose(self):
        h = self.env.scene["handoff"]
        return np.array([*h["place_xy_m"], h["amr_deck_m"] + self.half_z()]), h["place_yaw_rad"]

    def place(self):
        centre, yaw = self.place_pose()
        top = centre[2] + self.half_z()
        over = self.rims(centre, yaw, top + self.LIFT)
        # One joint-space move from wherever the rigid turn left the hands, then straight down to
        # 2 mm above the rollers.
        yield self.move_arms(over, self.closure, 2.0, yaw, DOWN)
        yield from self.carry(self.rims(centre, yaw, top + .002), yaw, 1.2)
        self.place_yaw = yaw

    def release(self):
        # Open with a gripper-only action: it never depends on an arm target solving.
        yield {"grippers": {"left": 0., "right": 0.}, "duration_s": .6}
        yield from self.line_arms({s: p + [0., 0., .10] for s, p in self.tcps.items()}, 0., .8, self.place_yaw, DOWN)
