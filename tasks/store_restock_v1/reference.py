"""Privileged poses in, ordinary end-effector actions (plus waist and head joints) out.

Turn to the stock shelf, take the bottle from the front row, turn to the lanes, set it on the loading
end of the target lane and let it slide down to the queue (the shelf slopes 7 degrees toward the store).

The steps (fetch, stow, unstow, shelve) are shared by the harder store tasks, which compose them.
Lessons from the physics runs are noted where they shaped a step.
"""

import numpy as np

from rrl.subjects.cartesian import CartesianScript

WAIST = 1.55              # leg_joint4: +89 deg faces the stock shelf (+Y), -89 deg the lanes (-Y)
FACE_STOCK, FACE_LANES = np.pi / 2, -np.pi / 2     # gripper yaw (world) when facing each side
STOCK_OUT = .045          # hand line this far in front of the stock shelf edge: a carried bottle clears the lip


class Reference(CartesianScript):
    name = "reference"
    item = None            # None: the task's target
    lane = None            # None: the task's target lane
    closure = .72          # 65 mm bottle: firm two-jaw grip (store v0)
    preclose = .45         # ~80 mm opening, fingers clear the 10.5 cm-spaced neighbours
    guide = .52            # fingers just off the 65 mm bottle: it can right itself but not fall (store v0)
    SETTLE_S = 1.0         # hold still before declaring done, so the last bottle's 0.5 s rest is seen
    # Pads stop 8 mm short of the bottle axis (palm clears the radius) and 15 mm above its centre.
    reach_short, grip_up = .008, .015
    insert_depth = .07     # bottle centre this far into the lane's loading end
    clearance = .05        # bottle base above the loading edge while moving in

    # ---------------------------------------------------------------- task plan
    def plan(self):
        r = self.env.scene["restock"]
        item = self.item or self.env.task.target
        return r, item, self.lane_x(self.lane)

    def lane_x(self, lane):
        r = self.env.scene["restock"]
        return r["lane_x_m"] if lane is None else r["lane_xs_m"][lane - 1]

    def sequence(self):
        r, item, lane_x = self.plan()
        yield from self.fetch(item)
        yield from self.stow(lane_x)
        yield {"duration_s": self.SETTLE_S}

    # ---------------------------------------------------------------- steps
    def turn(self, waist, head_pitch, duration=2.0):
        """Turn the waist (and pitch the head) with the arms holding their joint angles, so they swing
        round rigidly with the torso; then let the waist settle and note where the hand ended up.
        Chasing a new hand target during a turn makes the elbow swing out into the shelves."""
        yield {"joints": {"leg_joint4": waist, "head_joint1": 0., "head_joint2": head_pitch}, "duration_s": duration}
        yield {"duration_s": .6}
        self.tcp = self.env.data.body(self.env.robot["arms"][self.arm]["tcp"]).xpos.copy()

    def out_y(self):
        return self.env.scene["restock"]["edge_m"] - STOCK_OUT

    def retract(self, grip, yaw):
        """Pull the hand in toward the body before a rigid turn if it is still reaching toward a
        shelf: with the arm out at a lane's standby point the turn swept a finger into a bay post
        (path_check, fill-lane task, second bottle)."""
        if self.tcp is None:
            return
        limit = self.env.scene["restock"]["edge_m"] - .12
        if abs(self.tcp[1]) > limit:
            yield from self.line([self.tcp[0], np.sign(self.tcp[1]) * limit, self.tcp[2]], grip, .8, yaw)

    def carry_z(self):
        r = self.env.scene["restock"]
        return r["lane_back_z_m"] + self.clearance + self.env.task.half_extents[self.env.task.target][2] + self.grip_up

    def fetch(self, item):
        """Stock shelf -> bottle in hand, held near the waist axis at carrying height."""
        bottle = self.env.data.body(item).xpos.copy()
        grasp = bottle + [0., -self.reach_short, self.grip_up]
        # Way points stay within the reach map of tools/reach_waist: 8 cm back from a bottle is
        # reachable; closer to the body is not.
        before = grasp - [0., .08, 0.]
        if self.tcp is not None and self.tcp[1] < 0:           # coming back from the lanes
            yield from self.retract(0., FACE_LANES)
        yield from self.turn(WAIST, .15)
        # From the tucked arm straight-line IK steps fail (too close to the body); one joint-space
        # move unfolds the arm to the point in front of the bottle (collision-free in path_check).
        yield self.move(before, self.preclose, 1.6, FACE_STOCK)
        yield from self.line(grasp, self.preclose, .9, FACE_STOCK)
        yield self.move(grasp, self.closure, .6, FACE_STOCK)
        lifted = grasp + [0., 0., .03]                  # over the 12 mm shelf lip
        yield from self.line(lifted, self.closure, .5, FACE_STOCK)
        yield from self.line([lifted[0], self.out_y(), lifted[2]], self.closure, .6, FACE_STOCK)
        # Slide toward the waist axis and down to carrying height, so the rigid swing keeps the
        # bottle inside the corridor. Not closer than x = 0.20: at 0.08 the IK needed a different arm
        # posture and the switch flung the bottle at 2 m/s (store_v1_ref7, 4 of 10 episodes).
        yield from self.carry([.20, self.out_y(), lifted[2]], FACE_STOCK)
        yield from self.carry([.20, self.out_y(), self.carry_z()], FACE_STOCK)

    CARRY_SPEED = .15     # m/s with a bottle in hand: at 0.7 m/s it slipped out and flew (store_v1_ref6)

    def carry(self, xyz, yaw):
        """Straight-line move with the bottle held, its duration set by distance at CARRY_SPEED."""
        distance = float(np.linalg.norm(np.asarray(xyz, float) - self.tcp))
        yield from self.line(xyz, self.closure, max(.5, distance / self.CARRY_SPEED), yaw)

    def stow(self, lane_x, insert_depth=None):
        """Bottle in hand -> standing at the loading end of a lane, released, hand back out."""
        r = self.env.scene["restock"]
        depth = self.insert_depth if insert_depth is None else insert_depth
        half = self.env.task.half_extents[self.env.task.target][2]
        edge, back = r["edge_m"], r["lane_back_z_m"]
        tan = np.tan(np.radians(r["slope_deg"]))
        carry_z = self.carry_z()
        standby = [lane_x, -edge + .03, carry_z]        # 8 cm back from the lane's loading point
        yield from self.turn(-WAIST, .20, 3.0)
        # One joint-space move from wherever the rigid turn left the hand (the waist axis is neither
        # vertical nor at the base origin). Straight-line steps from there sit at the edge of the
        # IK's reach: in physics they failed, the hand later jumped and threw the bottle (store_v1_ref1).
        # 2 s with a bottle in hand: at 1.4 s the swing reached 1.1 m/s and knocked the bottle 43
        # degrees askew in the grip (store_v1_ref3, tools/trace_object).
        yield self.move(standby, self.closure, 2.0, FACE_LANES)
        # Into the loading end, down to 1 cm above the shelf there, release, back out. Facing -Y the
        # hand is on the corridor side of the bottle: pads 8 mm short of its axis.
        y_in = -edge - depth
        yield from self.line([lane_x, y_in + self.reach_short, carry_z], self.closure, 1.2, FACE_LANES)
        # Base 3 mm over the shelf: released from 1 cm the bottle landed with a wobble, slid, and
        # toppled at the queue in every episode of store_v1_ref2.
        down = np.array([lane_x, y_in + self.reach_short, back - depth * tan + .003 + half + self.grip_up])
        yield from self.line(down, self.closure, .8, FACE_LANES)
        yield from self.release(down, standby)

    def release(self, down, standby):
        """Open fully (the fingers are above the dividers) so they do not drag the bottle, let it
        start sliding, then back out of the lane in one joint-space move."""
        yield self.move(down, 0., .4, FACE_LANES)
        yield self.move(down, 0., .4, FACE_LANES)
        yield from self.line(down + [0., .06, .02], 0., .5, FACE_LANES)
        yield self.move(standby, 0., 1.0, FACE_LANES)

    def unstow(self, obj, lane_x):
        """A bottle standing at the loading end of a lane -> in hand, back in the corridor."""
        r = self.env.scene["restock"]
        bottle = self.env.data.body(obj).xpos.copy()
        grasp = bottle + [0., self.reach_short, self.grip_up]
        standby = [lane_x, -r["edge_m"] + .03, grasp[2] + .04]
        yield from self.turn(-WAIST, .20, 3.0)
        yield self.move(standby, self.preclose, 1.4, FACE_LANES)
        yield from self.line(grasp + [0., .06, 0.], self.preclose, .6, FACE_LANES)
        yield from self.line(grasp, self.preclose, .6, FACE_LANES)
        yield self.move(grasp, self.closure, .6, FACE_LANES)
        yield from self.line(grasp + [0., 0., .04], self.closure, .5, FACE_LANES)     # base over the dividers
        yield from self.line(standby, self.closure, .8, FACE_LANES)

    def shelve(self, slot_x):
        """Bottle in hand -> standing upright in a free front-row slot of the stock shelf."""
        r = self.env.scene["restock"]
        half = self.env.task.half_extents[self.env.task.target][2]
        top = r["stock_top_m"]
        z = top + .012 + .015 + half + self.grip_up      # base over the lip
        yield from self.retract(self.closure, FACE_LANES)
        yield from self.turn(WAIST, .15, 3.0)
        yield self.move([slot_x, self.out_y(), z], self.closure, 1.4, FACE_STOCK)
        slot_y = r["edge_m"] + .007 + .0325 + .014 - self.reach_short
        yield from self.line([slot_x, slot_y, z], self.closure, .8, FACE_STOCK)
        down = [slot_x, slot_y, top + .004 + half + self.grip_up]
        yield from self.line(down, self.closure, .6, FACE_STOCK)
        # A bottle taken from a sloped lane hangs 7 degrees askew in the hand; set down like that
        # it leaned on the row behind (misplaced task). Loosen to a guiding opening first so it
        # stands up square between the fingers, then open fully so they do not drag it.
        yield self.move(down, self.guide, .5, FACE_STOCK)
        yield self.move(down, self.guide, .4, FACE_STOCK)
        yield self.move(down, 0., .5, FACE_STOCK)
        yield self.move(down, 0., .3, FACE_STOCK)
        yield from self.line([slot_x, self.out_y(), down[2] + .02], 0., .6, FACE_STOCK)
