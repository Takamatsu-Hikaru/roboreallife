"""Set the new tote down, raise it 2 cm and slide it 6.8 cm down the line until it bumps the waiting
tote (moving it a few millimetres, well inside the 2 cm undisturbed limit), bring it back and set it
down as the reference does. Only queue_untouched should fail."""

import numpy as np

from ..reference import DOWN, Reference


class NudgeQueue(Reference):
    name = "nudge_queue"
    DY = -.068              # free gap to the waiting tote is 6 cm (P1 sweep: 6.2-7.5 cm all bump it)

    def place(self):
        yield from super().place()
        start = {s: np.asarray(p, float).copy() for s, p in self.tcps.items()}
        yaw = self.place_yaw
        up = {s: p + [0., 0., .02] for s, p in start.items()}
        yield from self.line_arms(up, self.closure, .4, yaw, DOWN)
        yield from self.line_arms({s: p + [0., self.DY, 0.] for s, p in up.items()}, self.closure, 1.9, yaw, DOWN)
        yield from self.line_arms(up, self.closure, 1.4, yaw, DOWN)
        yield from self.line_arms(start, self.closure, .6, yaw, DOWN)
