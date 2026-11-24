"""Two-hand reach map for top-down pinches: both TCPs point straight down, fingers closing along
world Y, at (x, +/-half_span, z). Uses the episode's own IK from the initial pose.

    python -m tools.reach_dual tasks/pharmacy_pick_v0 --xs .40,.50,.60 --zs .80,.90 --spans .16
    python -m tools.reach_dual tasks/pharmacy_pick_v0 --legs 0.2,0.4,0.2 ...   # try another leg posture

Prints one line per (x, z, span): position/rotation error per arm and robot-scene contacts.
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.control import Controller, _joint_ik
from rrl.sim.env import Env

DOWN = np.array([np.cos(np.pi/4), 0., np.sin(np.pi/4), 0.])   # hand +X tipped to world -Z


def floats(text):
    return [float(v) for v in text.split(",")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--xs", type=floats, default=[.40, .45, .50, .55, .60])
    parser.add_argument("--zs", type=floats, default=[.75, .80, .85, .90, .95])
    parser.add_argument("--spans", type=floats, default=[.16])
    parser.add_argument("--ys", type=floats, default=[0.], help="tote centre Y positions (hands at y +/- span)")
    parser.add_argument("--legs", type=floats, help="leg_joint1..3 to use instead of the task's initial pose")
    parser.add_argument("--waist", type=float, default=0., help="leg_joint4 (waist yaw) in radians")
    parser.add_argument("--hand-yaw", type=floats, default=[0., 0.],
                        help="left,right hand yaw about world Z in degrees (180 is the same pinch, flipped)")
    parser.add_argument("--pitch", type=float, default=90., help="hand pitch below level in degrees (90 = straight down)")
    args = parser.parse_args()
    tip = np.deg2rad(args.pitch) / 2
    down = np.array([np.cos(tip), 0., np.sin(tip), 0.])
    env = Env(args.task)
    env.reset(next(iter(env.task.init_states)))
    m, d = env.model, env.data
    if args.legs:
        for name, angle in zip(("leg_joint1", "leg_joint2", "leg_joint3"), args.legs):
            d.joint(name).qpos[0] = angle
    d.joint("leg_joint4").qpos[0] = args.waist
    mujoco.mj_forward(m, d)
    initial = d.qpos.copy()
    limits = Controller(env, "ee_position").limits
    base = m.body(env.robot["base_body"]).id
    print("shoulders:", {side: np.round(d.xpos[m.body(f"{side}_arm_link1").id], 3).tolist()
                         for side in ("left", "right") if mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, f"{side}_arm_link1") >= 0})
    for x in args.xs:
        for z in args.zs:
            for span, yc in ((s, c) for s in args.spans for c in args.ys):
                d.qpos[:] = initial
                mujoco.mj_forward(m, d)
                inv = d.xquat[base].copy(); inv[1:] *= -1
                report, ok = [], True
                for side, y, yaw in (("left", yc + span, args.hand_yaw[0]), ("right", yc - span, args.hand_yaw[1])):
                    half = np.deg2rad(yaw) / 2
                    hand = np.empty(4); mujoco.mju_mulQuat(hand, np.array([np.cos(half), 0, 0, np.sin(half)]), down)
                    local = np.empty(4); mujoco.mju_mulQuat(local, inv, hand)
                    arm = env.robot["arms"][side]
                    world = np.array([x, y, z])
                    target = {"position": (d.xmat[base].reshape(3, 3).T @ (world - d.xpos[base])).tolist(),
                              "quat": local.tolist()}
                    try:
                        solution = _joint_ik(env, arm, target, limits)
                    except ValueError as exc:
                        report.append(f"{side}: IK FAIL ({str(exc)[:40]})"); ok = False
                        continue
                    for joint, angle in solution.items():
                        d.joint(joint).qpos[0] = angle
                    mujoco.mj_forward(m, d)
                    tcp = m.body(arm["tcp"]).id
                    res = np.empty(3); mujoco.mju_subQuat(res, hand, d.xquat[tcp])
                    pos = np.linalg.norm(world - d.xpos[tcp]) * 1000
                    ok &= pos < 5 and np.linalg.norm(res) < .05
                    report.append(f"{side}: {pos:.1f}mm {np.linalg.norm(res):.3f}rad")
                self_hits = sorted({(m.body(m.geom_bodyid[c.geom[0]]).name, m.body(m.geom_bodyid[c.geom[1]]).name)
                                    for c in d.contact if c.dist < -.002
                                    and m.body_rootid[m.geom_bodyid[c.geom[0]]] == base
                                    and m.body_rootid[m.geom_bodyid[c.geom[1]]] == base})
                print(f"{'OK ' if ok and not self_hits else 'BAD'} x={x:.2f} y={yc:+.2f} z={z:.2f} span={span:.2f}  "
                      + "  ".join(report) + (f"  self-contact {self_hits[:3]}" if self_hits else ""))


if __name__ == "__main__":
    main()
