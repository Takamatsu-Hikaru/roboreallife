"""Privileged poses in, ordinary right-arm end-effector actions out: induct one parcel."""

from math import atan2

import numpy as np

from rrl.subjects.cartesian import CartesianScript


class Reference(CartesianScript):
    name = "reference"
    item = "parcel_01"
    drop_y_offset = 0.
    # 90 mm cartons: bilateral contact near 37% closure on the 136 mm stroke, plus squeeze.
    closure = .43
    preclose = .21        # ~110 mm opening: clears the carton and the neighbours on the table
    bite = .04            # TCP depth behind the parcel's rear face; the palm stays 13 mm clear

    def sequence(self):
        r = self.env.scene["induct"]
        half = np.asarray(self.env.task.half_extents[self.item])
        body = self.env.data.body(self.item)
        centre = body.xpos.copy()
        # Approach along the parcel's own long axis: the layout turns it up to +-6 degrees.
        yaw = atan2(body.xmat[3], body.xmat[0])
        normal = np.array([np.cos(yaw), np.sin(yaw), 0.])
        # 20 mm above the centre keeps the wrist clear of the table top.
        grasp = centre - (half[0] - self.bite) * normal + [0., 0., .02]
        behind = grasp - .05 * normal
        # Leave the tucked start pose through a central waypoint (the IK is local).
        yield self.move([.40, -.45, 1.00], self.preclose, 1.0)
        yield from self.line(behind + [0., 0., .08], self.preclose, 1.0, yaw)
        yield from self.line(behind, self.preclose, .7, yaw)
        yield from self.line(grasp, self.preclose, .8, yaw)
        yield self.move(grasp, self.preclose, .2, yaw)
        yield self.move(grasp, self.closure, .6, yaw)
        # Rise until the parcel clears the parcels still on the table, move beside the belt, descend
        # there (high poses in front of the body are out of reach), then slide over the open side.
        high = r["table_stock_top_m"] + half[2] + .05
        low = r["belt_top_m"] + half[2] + .015 + .02
        # Keep the grasp yaw for the whole carry: twisting the wrist mid-air loosens a carton held by
        # the inner knuckles. A few degrees of yaw inside the frame is fine.
        self.yaw = yaw
        yield from self.line(grasp + [0., 0., .03], self.closure, .5, yaw)
        yield from self.line([grasp[0] - .02, grasp[1], high], self.closure, .8, yaw)
        zone = np.array(r["zone_centre_m"]) + [0., self.drop_y_offset]
        tcp_x = zone[0] - (half[0] - self.bite)
        yield from self.line([r["aisle_x_m"] + .03, -.45, high], self.closure, 1.8, yaw)
        yield from self.line([r["aisle_x_m"] + .03, -.45, low], self.closure, 1.0, yaw)
        yield from self.line([tcp_x, zone[1], low], self.closure, 1.4, yaw)
        # Let go 1 cm above the belt: pressing the carton onto the belt while still gripped makes the
        # fingers chatter and pushes the carton around.
        down = np.array([tcp_x, zone[1], r["belt_top_m"] + half[2] + .010 + .02])
        yield from self.line(down, self.closure, .6, yaw)
        yield from self.release(down)
        yield {"done": True}

    def release(self, down):
        yield self.move(down, 0., .4, self.yaw)
        yield from self.line(down + [0., 0., .05], 0., .4, self.yaw)
        yield from self.line(down + [-.05, 0., .05], 0., .4, self.yaw)
