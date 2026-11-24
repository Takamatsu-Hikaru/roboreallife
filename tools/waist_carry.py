"""Where a two-hand carry ends up after a rigid waist turn.

Solve both arms for a top-down pinch at (x, +/-span, z) with the waist straight, then turn the waist
with the arm joints locked and print the hand midpoint (the carried object's centre line) and the
hands' yaw for each waist angle. Used to lay out stations around a fixed-base robot.

    python -m tools.waist_carry tasks/warehouse_tote_v0 --x .50 --z .875 --span .14 --waists=-.785,0,.785
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.control import Controller, _joint_ik
from rrl.sim.env import Env

DOWN = np.array([np.cos(np.pi/4), 0., np.sin(np.pi/4), 0.])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--x", type=float, default=.50)
    parser.add_argument("--z", type=float, default=.875)
    parser.add_argument("--span", type=float, default=.14)
    parser.add_argument("--waists", type=lambda t: [float(v) for v in t.split(",")], default=[-.785, 0., .785])
    args = parser.parse_args()
    env = Env(args.task)
    env.reset(next(iter(env.task.init_states)))
    m, d = env.model, env.data
    d.joint("leg_joint4").qpos[0] = 0.
    mujoco.mj_forward(m, d)
    limits = Controller(env, "ee_position").limits
    base = m.body(env.robot["base_body"]).id
    inv = d.xquat[base].copy(); inv[1:] *= -1
    local = np.empty(4); mujoco.mju_mulQuat(local, inv, DOWN)
    for side, y in (("left", args.span), ("right", -args.span)):
        world = np.array([args.x, y, args.z])
        target = {"position": (d.xmat[base].reshape(3, 3).T @ (world - d.xpos[base])).tolist(), "quat": local.tolist()}
        for joint, angle in _joint_ik(env, env.robot["arms"][side], target, limits).items():
            d.joint(joint).qpos[0] = angle
    tcps = {s: m.body(env.robot["arms"][s]["tcp"]).id for s in ("left", "right")}
    for waist in args.waists:
        d.joint("leg_joint4").qpos[0] = waist
        mujoco.mj_forward(m, d)
        left, right = d.xpos[tcps["left"]], d.xpos[tcps["right"]]
        mid = (left + right) / 2
        along = left - right
        yaw = np.degrees(np.arctan2(along[1], along[0])) - 90      # object yaw: its +Y points to the left hand
        tilt = np.degrees(np.arcsin(along[2] / np.linalg.norm(along)))
        print(f"waist {waist:+.3f}: centre ({mid[0]:+.4f}, {mid[1]:+.4f}, {mid[2]:.4f})  object yaw {yaw:+.2f} deg  "
              f"hand-line tilt {tilt:+.2f} deg  left {np.round(left, 4).tolist()}  right {np.round(right, 4).tolist()}")


if __name__ == "__main__":
    main()
