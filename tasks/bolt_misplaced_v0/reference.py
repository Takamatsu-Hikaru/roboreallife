"""L4: an M20 has been mixed into the M16 bin (a shallow tray-bin with 45 mm walls). Pick it out and drop
it into the M20 bin; the three M16 in the bin stay where they stand.

The M20 stands in the front row (left or right), an M16 beside it 75 mm away and two M16 in the back
row 60 mm behind. The level hand comes in from the robot side at the M20's top: the pads close 8.5 mm
below its tip, so the fingers (10 mm below the TCP) pass 4 mm over the 70 mm M16 and the palm (34 mm
below the TCP, 53 mm behind it) stays above the 45 mm walls. Then the bolt goes straight up and over
to the M20 bin as in L1 (tasks/bolt_sort_v0/reference.py)."""

from math import radians

import numpy as np

from tasks.bolt_sort_v0.reference import Reference as _L1


class Reference(_L1):
    name = "reference"
    item = "bolt_m20"
    bin = "bin_m20"
    BELOW_TOP = .0085      # TCP this far below the bolt's tip
    APPROACH_RISE = .06
    preclose = .75         # ~36 mm opening (fingers 45 mm either side of the axis, not 60): clears the M20 bin's wall
    LEFT_YAW = radians(10)    # left front place: pointing straight ahead, the line in from the waypoint fails IK
    BIN_YAW = {"bin_m24": radians(45)}   # the far-left bin (only wrong_bin goes there), as in bolt_multi_v0

    def grasp_point(self, item):
        half_z = self.env.task.half_extents[item][2]
        centre = self.env.data.body(item).xpos.copy()
        bottom = centre[2] - half_z
        return np.array([centre[0], centre[1], bottom + 2 * half_z - self.BELOW_TOP]), bottom

    def fetch(self, item, first=True):
        # Turned 10 degrees left for the left front place (sequential IK fails at yaw 0 there); straight
        # ahead for the right one, where a turned hand swings the wrist over the tray.
        centre = self.env.scene["sort"]["bins_y_m"]["bin_m16"]
        self.GRASP_YAW = self.LEFT_YAW if self.env.data.body(item).xpos[1] > centre else 0.
        yield from super().fetch(item, first)

    def lift(self):
        # Straight up out of the bin (no step back: the M16 beside and behind it), then to carrying height.
        grasp = self.grasp
        self.high = self.carry_height()
        yield from self.line(grasp + [0., 0., .03], self.closure, .5, self.yaw)
        yield from self.line([grasp[0], grasp[1], self.high], self.closure, .8, self.yaw)
