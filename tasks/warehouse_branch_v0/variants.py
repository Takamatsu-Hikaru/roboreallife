"""Legal variations (the L1 ones, on this task's reference steps)."""

import numpy as np

from tasks.warehouse_tote_v0.variants import OffsetPlace as _Offset, SlowApproach as _Slow

from .reference import Reference


class OffsetPlace(_Offset, Reference):
    name = "offset_place"

    def place_pose(self):
        centre, yaw = Reference.place_pose(self)
        return centre + np.array([-0.04, 0., 0.]), yaw


class SlowApproach(_Slow, Reference):
    name = "slow_approach"
