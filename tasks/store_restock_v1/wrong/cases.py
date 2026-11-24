"""Declared wrong solutions for store_restock_v1. Each fails for the reasons listed in task.yaml."""

import mujoco
import numpy as np

from rrl.subjects.scripted import Noop  # noqa: F401  (stay still: the bottle stays on the shelf)
from ..reference import FACE_LANES, Reference


class WrongItem(Reference):
    """Restock the neighbouring stock bottle (another drink) into the right lane."""
    name = "wrong_item"

    def plan(self):
        r, item, lane_x = super().plan()
        stock = [n for n in self.env.task.half_extents if n.startswith("stock_") and n != item]
        here = self.env.data.body(item).xpos
        other = min(stock, key=lambda n: np.linalg.norm(self.env.data.body(n).xpos - here))
        self.item = other
        return r, other, lane_x


class WrongLane(Reference):
    """The right bottle into lane 5, next to the requested lane 4."""
    name = "wrong_lane"
    lane = 5


class NotReleased(Reference):
    """Carry the bottle into the lane and stop with the fingers still closed."""
    name = "not_released"

    def release(self, down, standby):
        yield self.move(down, self.closure, .6, FACE_LANES)


class LaidDown(Reference):
    """Restocks normally, then the bottle ends up lying along the lane: a check that the judge's
    upright condition catches a fallen bottle in this scene (tilted envelope on a 7-degree shelf).

    No robot motion within reach topples the bottle here: a knock after release (the bottle slides
    away first and the knock points are out of reach), a forward throw from 5 cm, and tipping the
    wrist 70 or 34 degrees (out of reach at the loading end) all left it standing (store_v1_laid1-3).
    So, like any scripted solution, it uses its privileged access: after the normal release it
    lays the settled bottle on its side, then lets physics settle it."""
    name = "laid_down"

    def release(self, down, standby):
        # Right after the hand opens, while the bottle is still sliding: success is confirmed (and
        # the episode ends) 0.5 s after it comes to rest upright.
        yield self.move(down, 0., .4, FACE_LANES)
        m, d = self.env.model, self.env.data
        body = m.body(self.item or self.env.task.target)
        adr, dof = m.jnt_qposadr[body.jntadr[0]], m.jnt_dofadr[body.jntadr[0]]
        lying = np.empty(4)
        mujoco.mju_mulQuat(lying, np.array([np.cos(np.pi / 4), np.sin(np.pi / 4), 0., 0.]), d.qpos[adr + 3:adr + 7])
        d.qpos[adr + 3:adr + 7] = lying               # axis along the lane
        d.qpos[adr + 2] -= self.env.task.half_extents[body.name][2] - .0325 - .005
        d.qvel[dof:dof + 6] = 0.
        mujoco.mj_forward(m, d)
        yield from self.line(down + [0., .06, .02], 0., .5, FACE_LANES)
        yield self.move(standby, 0., 1.0, FACE_LANES)
