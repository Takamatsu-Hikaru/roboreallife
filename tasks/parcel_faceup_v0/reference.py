"""L3: the target carton lies label-down. Grasp its long sides as in L1, lift it clear, turn the hand
half a turn about its own pointing axis (the carton turns over with it), then set it down in the frame
with the hand upside down and let go.

Upside down, the wrist camera hangs 4.8-9.1 cm below the hand axis, 17-20 cm behind the TCP. It must
stay outside the belt's near side rail (x < 0.52 m): the TCP stops at x = 0.685 m, so the carton lies
in the near part of the frame (its rear edge ~1 cm inside the frame line). The roll is done beside the
belt (FLIP_AT), high, in 20-degree steps (the IK is local; one big step flips the elbow). The carton then
moves slowly: upside down it is held by friction alone.
"""

from math import pi

import numpy as np

from tasks.parcel_induct_v0.reference import Reference as _Base


class Reference(_Base):
    name = "reference"
    item = "parcel_01"
    bite = .03              # 23 mm palm clearance; keeps the carton's rear edge inside the frame
    PLACE_TCP_X = .685      # upside down, the wrist camera clears the side rail only for x <= ~0.69
    ROLL_STEPS = 9
    ROLL_STEP_S = .5
    ROLL_SIGN = -1
    # Where the hand turns over: clear of the belt and the table (the carton swings within 9 cm of the
    # hand axis). At (0.50, -0.40) and at the aisle point the IK left the elbow low over the table, and the
    # upper arm touched the table top while the carton went down into the frame (tools/path_check).
    FLIP_AT = (.45, -.45)
    SLIDE_RISE = .03        # slide in 3 cm higher than needed: the upside-down elbow hangs low
    # The carried carton hangs ~3 cm low in the fingers: carried from the far slot at the usual height it
    # scraped over the near carton and twisted 10-23 degrees in the grip (admit a3, even states).
    HIGH_LIFT = .03
    LEVEL_ROLL = True       # it also turns about its long axis while the hand rolls over
    # Upside down, the loaded arm sags differently low over the belt than where the hang was measured:
    # it settled ~2 cm above the intended set-down (let go 2.3-2.7 cm over the belt; admit a5/a6). Wait,
    # measure the base again and correct once.
    SETTLE_BEFORE_RELEASE = .4
    REFINE_SET_DOWN = True
    # Grasp at the carton's mid-height (L1: 2 cm above it). Upside down, the hand then sits 2 cm higher
    # over the belt at the set-down: with the L1 grasp the hand stopped on the belt's near side in half
    # of the starts (commanding it lower lifted the carton instead; admit a7).
    GRASP_DZ = 0.

    def flip(self):
        spot = [*self.FLIP_AT, self.high]
        yield from self.line(spot, self.closure, 1.4, self.yaw)
        for k in range(1, self.ROLL_STEPS + 1):
            self.roll = self.ROLL_SIGN * pi * k / self.ROLL_STEPS
            yield self.move(spot, self.closure, self.ROLL_STEP_S, self.yaw)
        # Upside down the carton's centre is now GRASP_DZ above the TCP.
        self.centre_above_tcp = self.GRASP_DZ

    def carry(self):
        r = self.r
        yield from self.flip()
        # Slide in with the carton's base 3 cm (+ SLIDE_RISE) over the belt and its side rail.
        low = r["belt_top_m"] + self.half[2] - self.centre_above_tcp + .03 + self.SLIDE_RISE
        # Slowly: upside down the carton is held by friction alone and pivoted 15-35 degrees in the fingers
        # (and once slipped out) when this transfer took 0.6 s.
        yield from self.line([r["aisle_x_m"] + .03, -.45, self.high], self.closure, 1.6, self.yaw)
        yield from self.line([r["aisle_x_m"] + .03, -.45, low], self.closure, 1.4, self.yaw)
        yield from self.line([*self.place_tcp(), low], self.closure, 2.0, self.yaw)

    def place_tcp(self):
        zone = np.array(self.r["zone_centre_m"])
        return np.array([self.PLACE_TCP_X + self.PLACE_OFFSET[0], zone[1] + self.PLACE_OFFSET[1] + self.drop_y_offset])

    def release(self, down):
        if self.FAST_OPEN:
            # A drop: open and lift the hand in the same step, so the falling carton does not slide down
            # between the opening fingers (it stays "held" until it lands otherwise).
            pitch = getattr(self, "place_pitch", 0.)
            yield self.move(down + [0., 0., .05], 0., .1, self.yaw, pitch=pitch)
            yield from self.line(down + [-.05, 0., .05], 0., .4, self.yaw, pitch=pitch)
        else:
            yield from super().release(down)
