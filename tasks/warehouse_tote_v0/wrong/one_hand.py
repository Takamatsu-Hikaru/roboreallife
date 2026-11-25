"""Lift the tote one-handed: the left hand alone pinches its rim and tips the tote up 22 degrees about
the bottom edge of the right end, raising its centre about 5 cm; only then does the right hand pinch
the other rim. The two level it about its centre and add 8 mm, so the two-hand hold never lifts the
tote 3 cm (the place approach is lowered to match). Carried, turned and set down as the reference.
Only two_hands should fail.

(No truly one-handed carry exists for this tote: a single pinch on one end rim cannot hold it level,
and the open jaw cannot hook under the rim -- the knuckles would cut the end wall.)
"""

from math import cos, pi, sin

import mujoco
import numpy as np

from ..reference import DOWN, Reference


def qmul(a, b):
    out = np.empty(4)
    mujoco.mju_mulQuat(out, np.asarray(a, float), np.asarray(b, float))
    return out


def axis_quat(axis, angle):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    return np.array([cos(angle / 2), *(sin(angle / 2) * axis)])


def rotate(q, v):
    out = np.empty(3)
    mujoco.mju_rotVecQuat(out, np.asarray(v, float), np.asarray(q, float))
    return out


class OneHand(Reference):
    name = "one_hand"
    THETA = pi * 22 / 180   # tip by the left hand alone; at 25 degrees the tote slipped (warehouse P1 r4)
    LAST = .008             # two-hand lift after levelling; the waist turn adds about 1 cm more
    LIFT = .05              # place approach height: the reference's 8 cm would lift it again
    STEPS = 6

    def world_pose(self, xyz, quat):
        base = self.env.data.body(self.env.robot["base_body"])
        inv = base.xquat.copy()
        inv[1:] *= -1
        return {"position": (base.xmat.reshape(3, 3).T @ (np.asarray(xyz, float) - base.xpos)).tolist(),
                "quat": qmul(inv, quat).tolist()}

    def act_poses(self, poses, grips, duration):
        """poses: {side: (world xyz, world hand quaternion)}; grips: {side: closure}."""
        self.tcps.update({s: np.asarray(p, float) for s, (p, q) in poses.items()})
        return {"arms": {s: self.world_pose(p, q) for s, (p, q) in poses.items()},
                "grippers": dict(grips), "duration_s": duration}

    def pick(self):
        centre, yaw = self.tote()
        grasp = self.rims(centre, yaw, centre[2] + self.half_z())
        hand = qmul(axis_quat([0, 0, 1], yaw), axis_quat([0, 1, 0], DOWN))
        yield self.move_arms({s: p + [0., 0., .06] for s, p in grasp.items()}, 0., 2.0, yaw, DOWN)
        yield from self.line_arms(grasp, 0., .8, yaw, DOWN)
        yield self.act_poses({"left": (grasp["left"], hand)}, {"left": self.closure}, .6)
        along = np.array([-sin(yaw), cos(yaw), 0.])
        across = np.array([cos(yaw), sin(yaw), 0.])
        pivot = centre - .15 * along - np.array([0., 0., self.half_z()])
        period = self.env.scene["control_period_s"]
        step = round(round(2.4 / self.STEPS / period) * period, 6)

        def tipped(theta, side):
            q = axis_quat(across, theta)
            return pivot + rotate(q, grasp[side] - pivot), qmul(q, hand)

        for k in range(1, self.STEPS + 1):
            # The right hand follows its rim with the jaws open, so the rim stays between them.
            yield self.act_poses({s: tipped(self.THETA * k / self.STEPS, s) for s in ("left", "right")},
                                 {"left": self.closure, "right": 0.}, step)
        yield {"duration_s": .4}
        yield self.act_poses({s: tipped(self.THETA, s) for s in ("left", "right")},
                             {"left": self.closure, "right": self.closure}, .6)
        mid = pivot + rotate(axis_quat(across, self.THETA), centre - pivot)
        rel = {s: rotate(axis_quat(across, -self.THETA), tipped(self.THETA, s)[0] - mid) for s in ("left", "right")}
        for k in range(1, self.STEPS + 1):
            q = axis_quat(across, self.THETA * (1 - k / self.STEPS))
            yield self.act_poses({s: (mid + rotate(q, rel[s]), qmul(q, hand)) for s in ("left", "right")},
                                 {"left": self.closure, "right": self.closure}, step)
        yield from self.carry({s: mid + rel[s] + [0., 0., self.LAST] for s in ("left", "right")}, yaw, .8)
        self.carry_yaw = yaw
