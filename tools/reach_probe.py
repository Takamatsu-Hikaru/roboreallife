"""Check horizontal-approach poses with the episode's own IK: residuals and robot-scene penetration.

    python -m tools.reach_probe tasks/store_restock_v0 --points "0.40,-0.55,0.8025" "0.715,-0.1725,0.8145" --yaw 0
Each point is the TCP target in world metres; the approach is along +X rotated by --yaw (degrees).
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.control import Controller, _joint_ik
from rrl.sim.env import Env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--points", nargs="+", required=True)
    parser.add_argument("--yaw", type=float, default=0.0)
    parser.add_argument("--arm", default="right")
    parser.add_argument("--chain", action="store_true", help="solve each point from the previous solution, like a real motion")
    parser.add_argument("--ignore", nargs="*", default=[], help="body names whose contacts are expected (the grasped object)")
    args = parser.parse_args()
    env = Env(args.task)
    env.reset(next(iter(env.task.init_states)))
    m, d = env.model, env.data
    arm = env.robot["arms"][args.arm]
    limits = Controller(env, "ee_position").limits
    initial = d.qpos.copy()
    tcp, base = m.body(arm["tcp"]).id, m.body(env.robot["base_body"]).id
    yaw = np.deg2rad(args.yaw)
    quat = np.array([np.cos(yaw/2), 0, 0, np.sin(yaw/2)])
    for text in args.points:
        world = np.array([float(v) for v in text.split(",")])
        if not args.chain:
            d.qpos[:] = initial
        mujoco.mj_forward(m, d)
        inv = d.xquat[base].copy(); inv[1:] *= -1
        local = np.empty(4); mujoco.mju_mulQuat(local, inv, quat)
        target = {"position": (d.xmat[base].reshape(3, 3).T @ (world - d.xpos[base])).tolist(), "quat": local.tolist()}
        try:
            solution = _joint_ik(env, arm, target, limits)
        except ValueError as exc:
            print(f"BAD {text}: {exc}")
            continue
        for joint, angle in solution.items():
            d.joint(joint).qpos[0] = angle
        mujoco.mj_forward(m, d)
        res = np.empty(3); mujoco.mju_subQuat(res, quat, d.xquat[tcp])
        worst = (0.0, "")
        # Report every robot-scene contact deeper than 1 mm, not only the worst one.
        hits = sorted({(round(c.dist * 1000, 1), m.body(m.geom_bodyid[c.geom[0]]).name, m.body(m.geom_bodyid[c.geom[1]]).name)
                       for c in d.contact if c.dist < -.001
                       and (m.body_rootid[m.geom_bodyid[c.geom[0]]] == base) != (m.body_rootid[m.geom_bodyid[c.geom[1]]] == base)})
        if hits:
            print("     contacts:", hits[:6])
        for c in d.contact:
            a, b = c.geom
            ra, rb = m.body_rootid[m.geom_bodyid[[a, b]]] == base
            if m.body(m.geom_bodyid[a]).name in args.ignore or m.body(m.geom_bodyid[b]).name in args.ignore:
                continue
            if ra != rb and c.dist < worst[0]:
                worst = (c.dist, f"{m.geom(a).name} x {m.geom(b).name}")
        ok = np.linalg.norm(world - d.xpos[tcp]) < .005 and np.linalg.norm(res) < .05 and worst[0] >= -.001
        print(f"{'OK ' if ok else 'BAD'} {text}: pos_err={np.linalg.norm(world - d.xpos[tcp])*1000:.1f}mm "
              f"rot_err={np.linalg.norm(res):.3f}rad worst_contact={worst[0]*1000:.1f}mm {worst[1]}")


if __name__ == "__main__":
    main()
