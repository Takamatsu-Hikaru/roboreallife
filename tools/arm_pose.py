"""Solve an arm's joint angles for a TCP target (gripper pointing +X), print them as initial_joints
entries, and render the head camera with the arm in that pose.

    python -m tools.arm_pose tasks/parcel_induct_v0 --tcp 0.30,-0.25,1.10 -o out/probe/arm_pose.png
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image

from rrl.sim.control import Controller, _joint_ik
from rrl.sim.env import Env
from rrl.sim.render import Renderer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--tcp", required=True)
    parser.add_argument("--arm", default="right")
    parser.add_argument("--yaw", type=float, default=0.0, help="gripper yaw about world Z, degrees")
    parser.add_argument("-o", "--out", type=Path)
    parser.add_argument("--steps", type=int, default=1,
                        help="walk the TCP there in this many straight steps, solving each locally, so the "
                             "result stays on the same IK branch as the start pose")
    parser.add_argument("--from-ready", action="store_true", help="start from the robot.yaml ready pose")
    args = parser.parse_args()
    env = Env(args.task)
    env.reset(next(iter(env.task.init_states)))
    m, d = env.model, env.data
    arm = env.robot["arms"][args.arm]
    base = m.body(env.robot["base_body"]).id
    world = np.array([float(v) for v in args.tcp.split(",")])
    yaw = np.deg2rad(args.yaw)
    quat = np.array([np.cos(yaw/2), 0, 0, np.sin(yaw/2)])
    inv = d.xquat[base].copy(); inv[1:] *= -1
    local = np.empty(4); mujoco.mju_mulQuat(local, inv, quat)
    limits = Controller(env, "ee_position").limits
    if args.from_ready:
        for joint, angle in zip(arm["joints"], arm["ready"]):
            d.joint(joint).qpos[0] = angle
        mujoco.mj_forward(m, d)
    start = d.xpos[m.body(arm["tcp"]).id].copy()
    worst = 0.
    for k in range(1, args.steps + 1):
        point = start + (world - start) * k / args.steps
        target = {"position": (d.xmat[base].reshape(3, 3).T @ (point - d.xpos[base])).tolist(), "quat": local.tolist()}
        before = np.array([d.joint(j).qpos[0] for j in arm["joints"]])
        angles = _joint_ik(env, arm, target, limits)
        worst = max(worst, float(np.abs(np.array(list(angles.values())) - before).max()))
        for joint, angle in angles.items():
            d.joint(joint).qpos[0] = angle
        mujoco.mj_forward(m, d)
    print(f"largest joint change in one step: {worst:.3f} rad (a jump > 1 rad means an IK branch switch)")
    print("initial_joints:", {j: round(float(a), 4) for j, a in angles.items()})
    print("tcp:", d.xpos[m.body(arm["tcp"]).id].round(3).tolist())
    # How far the arm reaches out sideways and from the waist axis (elbow included): a waist turn
    # sweeps this radius through the corridor.
    links = {m.jnt_bodyid[m.joint(j).id] for j in arm["joints"]}
    reach = max(np.hypot(*d.xpos[b][:2]) for b in links)
    side = max(abs(d.xpos[b][1]) for b in links)
    print(f"arm links: max |y| {side:.3f} m, max horizontal radius {reach:.3f} m")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        renderer = Renderer(env)
        try:
            Image.fromarray(renderer.render("head")).save(args.out)
        finally:
            renderer.close()


if __name__ == "__main__":
    main()
