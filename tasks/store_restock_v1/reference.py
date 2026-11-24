"""Privileged poses in, ordinary end-effector actions (plus waist and head joints) out.

Turn to the stock shelf, take the bottle from the front row, turn to the lanes, set it on the loading
end of the target lane and let it slide down to the queue (the shelf slopes 7 degrees toward the store).
"""

import numpy as np

from rrl.subjects.cartesian import CartesianScript

WAIST = 1.55              # leg_joint4: +89 deg faces the stock shelf (+Y), -89 deg the lanes (-Y)
FACE_STOCK, FACE_LANES = np.pi / 2, -np.pi / 2     # gripper yaw (world) when facing each side


class Reference(CartesianScript):
    name = "reference"
    item = None            # None: the task's target
    lane = None            # None: the task's target lane
    closure = .72          # 65 mm bottle: firm two-jaw grip (store v0)
    preclose = .45         # ~80 mm opening, fingers clear the 9.5 cm-spaced neighbours
    # Pads stop 8 mm short of the bottle axis (palm clears the radius) and 15 mm above its centre.
    reach_short, grip_up = .008, .015
    insert_depth = .07     # bottle centre this far into the lane's loading end
    clearance = .05        # bottle base above the loading edge while moving in

    def plan(self):
        r = self.env.scene["restock"]
        item = self.item or self.env.task.target
        lane_x = r["lane_x_m"] if self.lane is None else self.env.scene["restock"]["lane_xs_m"][self.lane - 1]
        return r, item, lane_x

    def turn(self, waist, head_pitch, duration=2.0):
        """Turn the waist (and pitch the head) with the arms holding their joint angles, so they swing
        round rigidly with the torso; then let the waist settle and note where the hand ended up.
        Chasing a new hand target during a turn makes the elbow swing out into the shelves."""
        yield {"joints": {"leg_joint4": waist, "head_joint1": 0., "head_joint2": head_pitch}, "duration_s": duration}
        yield {"duration_s": .6}
        self.tcp = self.env.data.body(self.env.robot["arms"][self.arm]["tcp"]).xpos.copy()

    def sequence(self):
        r, item, lane_x = self.plan()
        half = self.env.task.half_extents[item][2]
        bottle = self.env.data.body(item).xpos.copy()
        grasp = bottle + [0., -self.reach_short, self.grip_up]
        # Way points stay within the reach map of tools/reach_waist: 8 cm back from a bottle or a lane
        # end is reachable; closer to the body than that is not.
        before = grasp - [0., .08, 0.]                  # in the corridor, in front of the bottle
        # 1. Face the stock shelf, then bring the open hand in front of the bottle.
        yield from self.turn(WAIST, .15)
        # From the tucked arm the straight-line IK steps fail (too close to the body); one joint-space
        # move unfolds the arm to the point in front of the bottle (checked collision-free by path_check).
        yield self.move(before, self.preclose, 1.6, FACE_STOCK)
        yield from self.line(grasp, self.preclose, .9, FACE_STOCK)
        yield self.move(grasp, self.closure, .6, FACE_STOCK)
        lifted = grasp + [0., 0., .03]                  # over the 12 mm shelf lip
        yield from self.line(lifted, self.closure, .5, FACE_STOCK)
        out = [lifted[0], .43, lifted[2]]               # bottle edge 6 mm clear of the lip (y 0.476)
        yield from self.line(out, self.closure, .6, FACE_STOCK)
        # 2. Turn to the lanes. The bottle hangs below the hand, its base above the loading edge.
        edge, back = r["edge_m"], r["lane_back_z_m"]
        tan = np.tan(np.radians(r["slope_deg"]))
        carry_z = back + self.clearance + half + self.grip_up
        standby = [lane_x, -edge + .03, carry_z]        # 8 cm back from the lane's loading point
        # Before turning, slide the bottle along the shelf front toward the waist axis (x ~ 0.08) and
        # up to carrying height, so the rigid swing keeps it inside the 0.95 m corridor.
        yield from self.line([.08, .43, out[2]], self.closure, 1.0, FACE_STOCK)
        yield from self.line([.08, .43, carry_z], self.closure, .6, FACE_STOCK)
        yield from self.turn(-WAIST, .20, 3.0)
        # As on the stock side: one joint-space move from wherever the rigid turn left the hand (the
        # waist axis is neither vertical nor at the base origin) to the standby point. Straight-line
        # steps from there sit at the edge of the IK's reach: in physics they failed, the hand later
        # jumped and threw the bottle (store_v1_ref1, 0/10).
        yield self.move(standby, self.closure, 1.4, FACE_LANES)
        # 3. Into the loading end, down to 1 cm above the shelf there, release, back out.
        y_in = -edge - self.insert_depth
        # Facing -Y the hand is on the corridor side of the bottle: pads 8 mm short of its axis.
        yield from self.line([lane_x, y_in + self.reach_short, carry_z], self.closure, 1.2, FACE_LANES)
        shelf_z = back - self.insert_depth * tan
        down = np.array([lane_x, y_in + self.reach_short, shelf_z + .01 + half + self.grip_up])
        yield from self.line(down, self.closure, .8, FACE_LANES)
        yield from self.release(down, standby)

    def release(self, down, standby):
        """Open, wait for the bottle to start sliding, back out of the lane."""
        yield self.move(down, self.preclose, .4, FACE_LANES)
        yield self.move(down, self.preclose, .4, FACE_LANES)
        yield from self.line(down + [0., .10, .03], self.preclose, .8, FACE_LANES)
        yield from self.line(standby, self.preclose, .6, FACE_LANES)
