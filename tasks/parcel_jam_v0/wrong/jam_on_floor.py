"""Pull the exception parcel out of the frame and drop it on the floor beside the belt (not into the
exception tray), then induct the 4417 carton correctly."""

import numpy as np

from ..reference import Reference


class JamOnFloor(Reference):
    name = "jam_on_floor"
    # Square to the robot, the parcel spans x 0.31-0.51 and y -0.465 to -0.375 under this TCP: it falls
    # between the infeed table (y < -0.50) and the belt side rail (x > 0.52).
    FLOOR_TCP = (.35, -.42)

    def clear_jam(self):
        yield from self.grab_jam()
        yield from self.line([self.r["aisle_x_m"] + .03, -.45, self.jam_high], self.JAM_CLOSURE, 1.0, self.jam_yaw)
        drop = np.array([*self.FLOOR_TCP, self.jam_high])
        yield from self.line_turning(drop, self.JAM_CLOSURE, 1.2, self.jam_yaw, 0.)
        yield self.move(drop, 0., .4, 0.)
        yield from self.line(drop + [0., 0., .04], 0., .3, 0.)
