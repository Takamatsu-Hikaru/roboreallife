"""Fixed-base counter transfer using contact from the right gripper."""

from math import radians

import numpy as np

from rrl.subjects.cartesian import CartesianScript
from rrl.subjects.scripted import Noop

__all__ = ["Reference", "Noop"]

DOWN = radians(80)
OPEN = .60
GRIP = .75


class Reference(CartesianScript):
    name = "reference"

    def sequence(self):
        key = self.env.task.target
        cup = self.env.data.body(key)
        half = self.env.task.half_extents[key][2]
        mat = self.env.scene["drying_mat_m"]
        target_xy = np.asarray(mat["xy"])

        grasp = cup.xpos.copy() + [0, 0, half]
        yield {"duration_s": .64}
        yield self.move(grasp + [0, 0, .087], OPEN, 1.66, pitch=DOWN)
        yield from self.line(grasp, OPEN, .60, pitch=DOWN)
        yield self.move(grasp, GRIP, .48, pitch=DOWN)
        lift = grasp + [0, 0, .092]
        yield from self.line(lift, GRIP, .68, pitch=DOWN)
        yield from self.line([*target_xy, lift[2]], GRIP, 1.2, pitch=DOWN)

        # Correct for the measured pose of the cup while the gripper is still holding it.
        hover = np.asarray([*target_xy, mat["top"] + 2*half + .025])
        yield from self.line(hover, GRIP, .47, pitch=DOWN)
        for _ in range(2):
            error = np.r_[target_xy, mat["top"] + half + .025] - cup.xpos
            hover += error
            yield self.move(hover, GRIP, .28, pitch=DOWN)
        down = hover - [0, 0, .021]
        yield from self.line(down, GRIP, .38, pitch=DOWN)
        yield self.move(down, OPEN, .42, pitch=DOWN)
        yield from self.line(down + [0, 0, .105], OPEN, .56, pitch=DOWN)
        yield {"duration_s": .84}
        yield {"done": True}
