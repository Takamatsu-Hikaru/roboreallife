"""Pinch the stopped tote's two rims, lift it 3 cm, set it back where it was and let go, then push it
down the line as the reference does. Only pushed_low should fail."""

from math import atan2

from ..reference import DOWN, Reference


class LiftBlocker(Reference):
    name = "lift_blocker"
    RAISE = .03

    def make_room(self):
        yield from self.turn_to(self.WAIST)
        body = self.env.data.body("tote_b")
        centre = body.xpos.copy()
        yaw = atan2(body.xmat[3], body.xmat[0])
        grasp = self.rims(centre, yaw, centre[2] + self.half_z())
        yield self.move_arms({s: p + [0., 0., .06] for s, p in grasp.items()}, 0., 2.0, yaw, DOWN)
        yield from self.line_arms(grasp, 0., .8, yaw, DOWN)
        yield self.move_arms(grasp, self.closure, .6, yaw, DOWN)
        yield from self.line_arms({s: p + [0., 0., self.RAISE] for s, p in grasp.items()}, self.closure, .8, yaw, DOWN)
        yield from self.line_arms({s: p + [0., 0., .002] for s, p in grasp.items()}, self.closure, .8, yaw, DOWN)
        yield {"grippers": {"left": 0., "right": 0.}, "duration_s": .6}
        yield from self.line_arms({s: p + [0., 0., .08] for s, p in grasp.items()}, 0., .8, yaw, DOWN)
        yield from super().make_room()
