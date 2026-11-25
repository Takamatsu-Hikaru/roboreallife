"""Privileged poses in, ordinary right-arm end-effector actions out."""

from math import atan2, cos, sin

import mujoco
import numpy as np

from rrl.subjects.scripted import Scripted


class Reference(Scripted):
    name = "reference"
    control_mode = "ee_position"
    item = "med_01"
    # The 116 mm carton reaches bilateral contact near 16% closure. This
    # little surplus holds its weight without squeezing it out of the pads.
    closure = .19
    # Hold still before declaring done. A released carton can bounce in the basket for ~0.4 s;
    # without this wait shelf_13 declared done 0.42 s into its 0.5 s rest window (run pharmacy_v3).
    SETTLE_S = 1.0

    def reset(self, rng):
        super().reset(rng)
        self.motion = self.sequence()

    def act(self, observation):
        return next(self.motion, {"done": True})

    def move(self, xyz, yaw, grip, duration, roll=0.):
        # Convert privileged world coordinates to the action's declared base frame.
        base = self.env.data.body(self.env.robot["base_body"])
        world_quat = np.array([cos(yaw/2), 0., 0., sin(yaw/2)])
        if roll:
            mujoco.mju_mulQuat(world_quat, world_quat.copy(), [cos(roll/2), sin(roll/2), 0., 0.])
        inverse = base.xquat.copy()
        inverse[1:] *= -1
        quat = np.empty(4)
        mujoco.mju_mulQuat(quat, inverse, world_quat)
        position = base.xmat.reshape(3, 3).T @ (xyz - base.xpos)
        return {"arm": "right", "position": position.tolist(), "quat": quat.tolist(),
                "grippers": {"right": grip}, "duration_s": duration}

    AISLE_Z = .80           # height of the lane the hand travels along in front of the shelf
    ROLL_ON_WITHDRAW = True # the 0.76 m level needs the wrist roll on the far slots (cart wall)

    def sequence(self):
        yield from self.fetch(self.item)
        yield from self.deliver()
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def pose_of(self, item):
        body = self.env.data.body(item)
        centre = body.xpos.copy()
        yaw = atan2(body.xmat[3], body.xmat[0])
        normal = np.array([cos(yaw), sin(yaw), 0.])
        return centre, yaw, normal

    def fetch(self, item):
        """From the aisle point: across in front of the slots, in, grasp, lift, back out to the aisle."""
        centre, yaw, normal = self.pose_of(item)
        grasp = centre + .010 * normal
        pre = centre - .080 * normal
        # Cross slots in front of all the boxes. A single joint-interpolated
        # move from ready to the far pregrasp would arc through the stock.
        aisle = np.array([.62, -.42, self.AISLE_Z])
        yield self.move(aisle, 0., 0, 1.)
        for lateral in np.linspace(aisle[1], pre[1], 4)[1:]:
            yield self.move(np.array([.62, lateral, self.AISLE_Z]), yaw, 0, .56)
        yield self.move(pre, yaw, 0, 1.2)
        yield self.move(pre, yaw, 0, .3)
        yield self.move(grasp, yaw, 0, .5)
        yield self.move(grasp, yaw, 0, .2)
        yield self.move(grasp, yaw, self.closure, .6)
        lifted = grasp + [0., 0., .045]
        yield self.move(lifted, yaw, self.closure, .42)
        yield from self.withdraw(lifted, pre, yaw)

    def deliver(self):
        destination = self.destination()
        yield self.move(destination + [0., 0., .06], 0., self.closure, 1.2)
        yield self.move(destination, 0., self.closure, .4)
        yield from self.release(destination)

    def withdraw(self, lifted, pre, yaw):
        clear = pre + [0., 0., .045]
        yield self.move(clear, yaw, self.closure, .7)
        yield self.move(pre, yaw, self.closure, .5)
        # On the two far slots the right elbow crosses the cart's inner wall.
        # Roll about the approach axis only once the carton has cleared the shelf.
        roll = 0.
        if not self.ROLL_ON_WITHDRAW:
            pass
        elif pre[1] > 0.:
            roll = 1.25
        elif pre[1] > -.14:
            roll = 1.75
        for lateral in np.linspace(clear[1], -.42, 4)[1:]:
            yield self.move(np.array([.62, lateral, self.AISLE_Z]), yaw, self.closure, .56, roll)

    def destination(self):
        return np.asarray(self.env.scene["reachability"]["release_world_m"])

    def release(self, destination):
        yield self.move(destination, 0., 0, .20)
        yield self.move(destination + [-.06, 0., .045], 0., 0, .34)
