"""Push the stopped tote with the hands staggered (the left one 10 cm short) so it slews round, then
push its nearest corner straight on down the line with both hands, turn back and do L1. The pushed
tote ends turned about 16 degrees, flat, released and wholly downstream (amr_01, P1). Only
pushed_straight should fail. The hands reach only ~1 cm past the downstream line, so with a slewed tote
cleared_first is marginal: with a 12 cm stagger, or without the second push, it failed too (P1 trials)."""

from math import pi

import numpy as np

from ..reference import DOWN, Reference


class SkewBlocker(Reference):
    name = "skew_blocker"
    SHIFT, STAGGER, SPREAD = .18, .10, .125
    REACH_Y = -.485          # hand TCP y at the end of the second push (the reference's reach)

    def make_room(self):
        x0 = self.env.scene["handoff"]["place_xy_m"][0]
        near_wall = self.env.data.body("tote_b").xpos[1] + .10
        yaw = -pi / 2
        yield from self.turn_to(self.WAIST)
        behind = {"left": [x0 + self.SPREAD, near_wall + .025, .95], "right": [x0 - self.SPREAD, near_wall + .025, .95]}
        yield self.move_arms(behind, 1., 2., yaw, DOWN)
        down = {s: [p[0], p[1], self.PUSH_Z] for s, p in behind.items()}
        yield from self.line_arms(down, 1., .6, yaw, DOWN)
        pushed = {s: [p[0], p[1] - self.SHIFT + (self.STAGGER if s == "left" else 0), self.PUSH_Z]
                  for s, p in down.items()}
        yield from self.line_arms(pushed, 1., 2.8, yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], .90] for s, p in pushed.items()}, 1., .6, yaw, DOWN)
        yield {"duration_s": .4}
        body = self.env.data.body("tote_b")
        R = body.xmat.reshape(3, 3)
        corners = [body.xpos + R @ np.array([sx * .1, sy * .15, 0.]) for sx in (-1, 1) for sy in (-1, 1)]
        cx, cy = max(corners, key=lambda c: c[1])[:2]
        cx = float(np.clip(cx, .05, .29))
        second = {"left": [cx + .035, cy + .03, .90], "right": [cx - .035, cy + .03, .90]}
        yield from self.line_arms(second, 1., 1.2, yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], self.PUSH_Z] for s, p in second.items()}, 1., .6, yaw, DOWN)
        far = {s: [p[0], self.REACH_Y, self.PUSH_Z] for s, p in second.items()}
        yield from self.line_arms(far, 1., 1.6, yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], .90] for s, p in far.items()}, 1., .6, yaw, DOWN)
        yield from self.line_arms(second, 1., .8, yaw, DOWN)
        yield from self.line_arms(behind, 1., 1., yaw, DOWN)
        yield from self.line_arms({s: [p[0], p[1], 1.02] for s, p in behind.items()}, 1., .4, yaw, DOWN)
        yield from self.turn_to(0.)
