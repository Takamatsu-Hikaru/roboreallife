"""Privileged poses in, ordinary right-arm end-effector actions out.

Three gum bottles stand in a row in the cut-down supply carton, in a different order in every state.
The right hand, pitched 80 deg down (90 puts the wrist on its joint limits), fingers closing along the
row (Y) and only pre-opened to ~61 mm so they pass between the neighbours, pinches each bottle with the
TCP level with its cap top: the gripper's palm housing starts just above the TCP and spans +-6.6 cm,
so any lower pinch swept the neighbouring caps (g1). It lifts the bottle clear of the carton walls and
the rack's 4 cm dividers, carries it to the slot whose price tag names its flavour, lowers it onto the
rack, opens to the same pre-shape and rises. The target (mint) goes last, so the adversarial variants
act on it.
"""

from math import atan2, pi

import numpy as np

from rrl.subjects.cartesian import CartesianScript

DOWN = pi * 80 / 180


class Reference(CartesianScript):
    name = "reference"
    arm = "right"
    closure = .74            # 48 mm bottle: first contact near 0.70
    OPEN = .60               # pre-shaped opening (~61 mm): the fully open jaws span +-9.5 cm
    ORDER = ("gum_berry", "gum_grapefruit", "gum_mint")
    SLOT_OF = {}             # bottle -> slot key, when not its own (wrong solutions)
    PAD_DOWN = 0.            # TCP level with the cap top (the pads reach 2.6 cm below it)
    ABOVE = .08              # pre-grasp clearance over the cap
    CARRY_BASE = .125        # bottle base over the counter while carrying: 2 cm over the caps of bottles
                             # already stocked (10.4 cm); at 7.5 cm later bottles knocked them over (g2)
    RACK = .012              # rack base top over the counter
    RELEASE_GAP = .004       # the last bottle's base over the rack when the hand opens
    PLACE_OFFSET = (0., 0.)  # the last bottle's place relative to its slot centre
    FIRST_S = 2.4
    STOP_AFTER = None        # declare done after this many bottles (wrong solutions)
    SETTLE_S = 1.0

    def bottle(self, key):
        body = self.env.data.body(key)
        return body.xpos.copy(), atan2(body.xmat[3], body.xmat[0])

    def slot(self, key, last):
        xy = np.array(self.env.scene["counter"]["gum_slots"][self.SLOT_OF.get(key, key)])
        return xy + (self.PLACE_OFFSET if last else 0.)

    def sequence(self):
        self.top = self.env.scene["counter"]["top_m"]
        for i, key in enumerate(self.ORDER):
            last = i == len(self.ORDER) - 1
            yield from self.pick(key, first=i == 0)
            yield from self.put(key, last)
            if self.STOP_AFTER == i + 1:
                yield {"done": True}
                return
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def pick(self, key, first):
        centre, yaw = self.bottle(key)
        half = self.env.task.half_extents[key][2]
        self.rise = half - self.PAD_DOWN                     # TCP above the bottle's centre
        grasp = centre + [0., 0., self.rise]
        above = grasp + [0., 0., self.ABOVE]
        if first:
            yield self.move(above, self.OPEN, self.FIRST_S, yaw, pitch=DOWN)
        else:
            yield from self.line(above, self.OPEN, 1.2, yaw, pitch=DOWN)
        yield from self.line(grasp, self.OPEN, .6, yaw, pitch=DOWN)
        yield self.move(grasp, self.closure, .5, yaw, pitch=DOWN)
        carry_z = self.top + self.CARRY_BASE + half + self.rise
        yield from self.line([*grasp[:2], carry_z], self.closure, .6, yaw, pitch=DOWN)
        # Measure the lifted bottle and make up any sag before crossing the walls.
        base = self.env.data.body(key).xpos[2] - half - self.top
        self.carry_z = carry_z + self.CARRY_BASE - base
        yield self.move([*grasp[:2], self.carry_z], self.closure, .3, yaw, pitch=DOWN)
        self.yaw = yaw

    def put(self, key, last):
        half = self.env.task.half_extents[key][2]
        target = self.slot(key, last)
        yield from self.line([*target, self.carry_z], self.closure, 1.2, 0., pitch=DOWN)
        gap_goal = self.RELEASE_GAP if last else .004
        # Centre the hanging bottle over the slot while it is still 2 cm up: shifting the hand with the
        # base already on the rack tipped the bottle 13-17 deg in the pads (g3).
        hover = np.array([*target, self.top + self.RACK + gap_goal + .02 + half + self.rise])
        yield from self.line(hover, self.closure, .6, 0., pitch=DOWN)
        for _ in range(2):
            pos = self.env.data.body(key).xpos
            gap = pos[2] - half - self.top - self.RACK
            hover = hover + [*(target - pos[:2]), gap_goal + .02 - gap]
            yield self.move(hover, self.closure, .3, 0., pitch=DOWN)
        down = hover - [0., 0., .02]
        yield from self.line(down, self.closure, .4, 0., pitch=DOWN)
        pos = self.env.data.body(key).xpos
        down = down + [0., 0., gap_goal - (pos[2] - half - self.top - self.RACK)]
        yield self.move(down, self.closure, .3, 0., pitch=DOWN)
        yield from self.release(down, last)

    def release(self, down, last):
        yield self.move(down, self.OPEN, .4, 0., pitch=DOWN)
        yield from self.line(down + [0., 0., self.ABOVE], self.OPEN, .5, 0., pitch=DOWN)
