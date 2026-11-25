"""Push and place as the reference, but let go of the new tote with the right hand first, pinch the
pushed tote's right rim (near its robot-side end) with that hand, and only then let go of the new
tote with the left: the pushed tote is still in a hand at the end. Only pushed_released should fail.
(The rim's far part is out of reach; pinching the thin near wall slipped -- warehouse P1 r1.)"""

from math import atan2

import numpy as np

from ..reference import DOWN, Reference


class HoldPushed(Reference):
    name = "hold_pushed"
    LX = -.075              # along the rim from the tote's centre: 7.5 cm toward the robot
    LIFT_B = 0.

    def release(self):
        left = np.asarray(self.tcps["left"], float)
        right = np.asarray(self.tcps["right"], float)
        yield {"grippers": {"right": 0.}, "duration_s": .6}
        self.tcps = {"right": right}
        body = self.env.data.body("tote_b")
        R = body.xmat.reshape(3, 3)
        yaw = atan2(body.xmat[3], body.xmat[0])
        rim = body.xpos + R @ np.array([self.LX, -.14, self.half_z() - .014])
        yield from self.line_arms({"right": right + [0., 0., .03]}, 0., .4, self.place_yaw, DOWN)
        yield from self.line_arms({"right": rim + [0., 0., .03]}, 0., 1.2, yaw, DOWN)
        yield from self.line_arms({"right": rim}, 0., .6, yaw, DOWN)
        yield {"grippers": {"right": self.closure}, "duration_s": .6}
        if self.LIFT_B:
            yield from self.line_arms({"right": rim + [0., 0., self.LIFT_B]}, self.closure, .8, yaw, DOWN)
        yield {"grippers": {"left": 0.}, "duration_s": .6}
        self.tcps = {"left": left}
        yield from self.line_arms({"left": left + [0., 0., .10]}, 0., .8, self.place_yaw, DOWN)
