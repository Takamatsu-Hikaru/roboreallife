"""Privileged poses in, ordinary right-arm end-effector actions out: restock one bottle."""

import numpy as np

from rrl.subjects.cartesian import CartesianScript


class Reference(CartesianScript):
    name = "reference"
    item = "drink_01"
    lane = None            # None: the task's target lane
    # 65 mm bottle: bilateral contact near 57% closure on the 136 mm stroke, plus squeeze.
    closure = .72
    preclose = .45         # ~80 mm opening: 7.5 mm per side around the bottle, fingers clear the neighbours
    guide = .52            # fingers just off the 65 mm bottle: it can right itself but cannot fall
    # Finger pads sit at the TCP; the palm is 53 mm behind it. Stop 8 mm short of the axis so the
    # palm clears the 32.5 mm radius, and grip 15 mm above the centre of mass so the bottle hangs
    # like a pendulum instead of spinning about the finger axis.
    grip_offset = np.array([-.008, 0., .015])

    def plan(self):
        r = self.env.scene["restock"]
        lane_y = r["lane_y_m"] if self.lane is None else r["lane_centres_world_y_m"][self.lane - 1]
        return r, lane_y

    def sequence(self):
        r, lane_y = self.plan()
        half = self.env.task.half_extents[self.item][2]
        dz = self.grip_offset[2]
        grasp = self.env.data.body(self.item).xpos.copy() + self.grip_offset
        behind = grasp - [.06, 0., 0.]
        behind[0] = min(behind[0], .26)            # behind the front row of bottles
        high = r["deck_z_m"] + 2 * half + half + .02 + dz      # carried bottle clears the tray stock
        # Leave the tucked start pose through a central waypoint (the IK is local).
        yield self.move([.40, -.45, 1.00], self.preclose, 1.0)
        yield from self.line([behind[0], behind[1], high], self.preclose, 1.0)
        yield from self.line(behind, self.preclose, .8)
        yield from self.line(grasp, self.preclose, .9)
        yield self.move(grasp, self.preclose, .2)
        yield self.move(grasp, self.closure, .6)
        yield from self.line(grasp + [0., 0., .03], self.closure, .5)
        yield from self.carry(r, lane_y, half, dz, high)
        yield {"done": True}

    def carry(self, r, lane_y, half, dz, high):
        # Slide along the rack front with the bottle bottom above the lane dividers, so a bottle that
        # has crept forward in the fingers cannot catch on them; enter the lane at that height, then
        # lower it onto the deck between the dividers (the fingers stay above them).
        slide_z = r["divider_top_m"] + .015 + half + dz
        aisle_x = r["aisle_x_m"]
        yield from self.line([self.tcp[0] - .03, self.tcp[1], high], self.closure, .9)
        # High poses in front of the body are out of reach: clear the tray stock while still beside
        # the rack, descend there, then slide along the rack front.
        yield from self.line([aisle_x - .04, -.42, high], self.closure, 2.6)
        yield from self.line([aisle_x, -.42, slide_z], self.closure, 1.2)
        # At this height the arm reaches the rack front only from x = 0.61 on, and not right in front
        # of the middle lanes: slide there 5 cm short of the lane and enter diagonally. The bottle
        # bottom is above the dividers, so neither the slide nor the diagonal can catch on them.
        yield from self.line([aisle_x + .02, lane_y - .05, slide_z], self.closure, 3.0)
        yield from self.insert(r, lane_y, slide_z, half, dz)

    def insert(self, r, lane_y, slide_z, half, dz):
        slot = np.array([r["insert_x_m"], lane_y, slide_z])
        yield from self.line(slot, self.closure, 1.6)
        down = np.array([slot[0], lane_y, r["deck_z_m"] + half + .002 + dz])
        yield from self.line(down, self.closure, 1.0)
        yield from self.release(down, r["aisle_x_m"])

    def release(self, down, aisle_x):
        # Loosen to a guide, let the bottle stand itself upright on the deck, then let go.
        yield self.move(down, self.guide, .4)
        yield self.move(down, self.guide, .4)
        yield self.move(down, self.preclose, .4)
        yield from self.line(down - [.08, 0., 0.], self.preclose, .5)
        yield from self.line(down - [.08, 0., -.04], self.preclose, .5)
