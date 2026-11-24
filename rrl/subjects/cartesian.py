"""Shared helper for scripted reference solutions that speak the ordinary ee_position action.

The ee_position controller interpolates in joint space, so one action between two distant poses
sweeps the TCP along an arc that can bulge into shelves or stock. `line` splits a move into short
segments so the hand follows the straight line between waypoints.
"""

from math import cos, sin

import mujoco
import numpy as np

from .scripted import Scripted


class CartesianScript(Scripted):
    control_mode = "ee_position"
    arm = "right"
    step_m = .05          # longest straight segment per action

    def reset(self, rng):
        super().reset(rng)
        self.motion = self.sequence()
        self.tcp = None   # last commanded world TCP position

    def act(self, observation):
        return next(self.motion, {"done": True})

    def sequence(self):
        raise NotImplementedError

    def move(self, xyz, grip, duration, yaw=0., joints=None, pitch=0.):
        """One action: world TCP position, yaw about world Z (radians), gripper closure 0..1, and
        optionally body joint targets (waist, head) applied in the same action. pitch tips the
        hand about its own Y axis after the yaw (0 keeps the gripper level)."""
        base = self.env.data.body(self.env.robot["base_body"])
        world_quat = np.array([cos(yaw/2), 0., 0., sin(yaw/2)])
        if pitch:
            tipped = np.empty(4)
            mujoco.mju_mulQuat(tipped, world_quat, np.array([cos(pitch/2), 0., sin(pitch/2), 0.]))
            world_quat = tipped
        inverse = base.xquat.copy()
        inverse[1:] *= -1
        quat = np.empty(4)
        mujoco.mju_mulQuat(quat, inverse, world_quat)
        position = base.xmat.reshape(3, 3).T @ (np.asarray(xyz, dtype=float) - base.xpos)
        self.tcp = np.asarray(xyz, dtype=float)
        action = {"arm": self.arm, "position": position.tolist(), "quat": quat.tolist(),
                  "grippers": {self.arm: grip}, "duration_s": duration}
        if joints:
            action["joints"] = dict(joints)
        return action

    def _local(self, xyz, yaw, pitch):
        """World TCP pose -> the action's base frame (position, quaternion)."""
        base = self.env.data.body(self.env.robot["base_body"])
        world_quat = np.array([cos(yaw/2), 0., 0., sin(yaw/2)])
        if pitch:
            tipped = np.empty(4)
            mujoco.mju_mulQuat(tipped, world_quat, np.array([cos(pitch/2), 0., sin(pitch/2), 0.]))
            world_quat = tipped
        inverse = base.xquat.copy()
        inverse[1:] *= -1
        quat = np.empty(4)
        mujoco.mju_mulQuat(quat, inverse, world_quat)
        position = base.xmat.reshape(3, 3).T @ (np.asarray(xyz, dtype=float) - base.xpos)
        return position.tolist(), quat.tolist()

    def move_arms(self, poses, grip, duration, yaw=0., pitch=0.):
        """One action moving several arms together: poses = {side: world TCP xyz}; every hand gets the
        same world yaw/pitch and gripper closure. Both chains share one interpolation clock."""
        arms = {}
        for side, xyz in poses.items():
            position, quat = self._local(xyz, yaw, pitch)
            arms[side] = {"position": position, "quat": quat}
        self.tcps = {side: np.asarray(xyz, dtype=float) for side, xyz in poses.items()}
        return {"arms": arms, "grippers": {side: grip for side in poses}, "duration_s": duration}

    def line_arms(self, poses, grip, duration, yaw=0., pitch=0.):
        """Both hands along straight lines from their last commanded TCPs, in short synchronous steps."""
        start = {side: np.asarray(self.tcps[side], dtype=float) for side in poses}
        end = {side: np.asarray(xyz, dtype=float) for side, xyz in poses.items()}
        n = max(1, int(np.ceil(max(np.linalg.norm(end[s] - start[s]) for s in poses) / self.step_m)))
        weights = np.ones(n)
        if n > 2:
            weights[[0, -1]] = 2.
        period = self.env.scene["control_period_s"]
        for k in range(1, n + 1):
            ticks = max(1, int(np.ceil(round(duration * weights[k - 1] / weights.sum() / period, 9))))
            yield self.move_arms({s: start[s] + (end[s] - start[s]) * k / n for s in poses}, grip,
                                 round(ticks * period, 6), yaw, pitch)

    def line(self, xyz, grip, duration, yaw=0., start=None, pitch=0.):
        """Straight-line motion from the last commanded TCP (or `start`) to xyz, split into short steps."""
        start = np.asarray(start if start is not None else self.tcp, dtype=float)
        end = np.asarray(xyz, dtype=float)
        n = max(1, int(np.ceil(np.linalg.norm(end - start) / self.step_m)))
        # Ease in and out: the first and last segments take twice as long, so a held object does not
        # see a velocity jump at every corner of the path.
        weights = np.ones(n)
        if n > 2:
            weights[[0, -1]] = 2.
        # The controller only accepts whole control periods; round each segment up to one.
        period = self.env.scene["control_period_s"]
        for k in range(1, n + 1):
            ticks = max(1, int(np.ceil(round(duration * weights[k - 1] / weights.sum() / period, 9))))
            yield self.move(start + (end - start) * k / n, grip, round(ticks * period, 6), yaw, pitch=pitch)
