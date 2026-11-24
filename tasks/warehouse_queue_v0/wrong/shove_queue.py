"""Set the tote down, then push it 14 cm down the line into the waiting tote (bumping it)."""

import numpy as np

from ..reference import DOWN, Reference


class ShoveQueue(Reference):
    name = "shove_queue"

    def release(self):
        yield from super().release()
        centre, yaw = self.place_pose()
        # Fingers down just behind the tote's near wall, then sweep along -Y.
        behind = {s: np.array([p[0], centre[1] + .13, centre[2] + .03]) for s, p in self.tcps.items()}
        yield self.move_arms(behind, 0., 1.2, yaw, DOWN)
        yield from self.line_arms({s: p + [0., -.14, 0.] for s, p in behind.items()}, 0., 2.0, yaw, DOWN)
