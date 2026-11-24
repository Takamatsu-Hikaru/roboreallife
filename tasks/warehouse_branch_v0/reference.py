"""L4: look at the conveyor inlet. If a tote occupies it, turn left instead and stage the tote on the
stand (the mirror image of the conveyor place); otherwise do L1."""

from tasks.warehouse_tote_v0.reference import Reference as _Base

import numpy as np


class Reference(_Base):
    name = "reference"
    MODE = None             # None: decide from what is on the conveyor; 'conveyor' / 'stage' force it

    def blocked(self):
        if self.MODE:
            return self.MODE == 'stage'
        h = self.env.scene['handoff']
        other = self.env.data.body('tote_b').xpos
        return abs(other[0] - h['place_xy_m'][0]) < .2 and abs(other[1] - h['place_xy_m'][1]) < .25

    def sequence(self):
        self.WAIST = 1.55 if self.blocked() else -1.55
        yield from super().sequence()

    def place_pose(self):
        h = self.env.scene['handoff']
        if self.WAIST > 0:
            return np.array([*h['stage_xy_m'], h['amr_deck_m'] + self.half_z()]), h['stage_yaw_rad']
        return super().place_pose()
