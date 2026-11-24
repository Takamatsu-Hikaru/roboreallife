"""Kinematic dry run of a scripted solution: no physics, the controller's own IK and joint-space
interpolation, collision checks at every interpolated pose.

Reports, per action: IK failure, large joint jumps (the IK fell back to a random restart), contacts
between the robot and any scene body other than the target, and - once the gripper closes on the
target - contacts between the carried target and the scene.

    python -m tools.path_check tasks/store_restock_v0 [--init tray_01] [--subject solutions.yaml#reference]
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.control import Controller, _cycles, _joint_ik
from rrl.sim.env import Env
from rrl.subjects.loader import subject_factory

SAMPLES = 6           # interpolated poses checked per action
JUMP_RAD = 1.0        # a single action moving any joint further than this is flagged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--init")
    parser.add_argument("--subject", default="solutions.yaml#reference")
    parser.add_argument("--max", type=int, default=200)
    args = parser.parse_args()
    env = Env(args.task)
    env.reset(args.init or next(iter(env.task.init_states)))
    m, d = env.model, env.data
    base = m.body(env.robot["base_body"]).id
    robot_root = m.body_rootid[base]
    target = m.body(env.task.target).id
    subject = subject_factory(args.task, args.subject)()
    subject.bind(env)
    subject.reset(np.random.default_rng(0))
    controller = Controller(env, subject.control_mode)
    arm = env.robot["arms"][getattr(subject, "arm", "right")]
    tcp = m.body(arm["tcp"]).id
    qadr = m.jnt_qposadr[[m.joint(j).id for j in arm["joints"]]]
    tjoint = m.body_jntadr[target]
    tq = m.jnt_qposadr[tjoint]
    closure = getattr(subject, "closure", 1.0)
    held = None            # target pose in the TCP frame while carried
    problems = 0

    def contacts():
        found = set()
        for c in d.contact[:d.ncon]:
            b1, b2 = m.geom_bodyid[c.geom[0]], m.geom_bodyid[c.geom[1]]
            if c.dist > -.002:
                continue
            r1, r2 = m.body_rootid[b1] == robot_root, m.body_rootid[b2] == robot_root
            # Geom names (instance_geom) say which part touches, e.g. bay1_shelf_4 vs a bottle.
            names = tuple(m.geom(g).name or m.body(b).name for g, b in zip(c.geom, (b1, b2)))
            other = b2 if r1 else b1
            # The fingers touching the task object being grasped (within 8 cm of the TCP) is expected.
            grasping = (m.body(other).name in env.task.half_extents
                        and np.linalg.norm(d.xpos[other] - d.xpos[tcp]) < .08)
            if r1 != r2 and target not in (b1, b2) and not grasping:
                found.add(("robot", *names, round(c.dist * 1000, 1)))
            elif held is not None and target in (b1, b2) and not (r1 or r2):
                found.add(("carried", *names, round(c.dist * 1000, 1)))
        return found

    for index in range(args.max):
        action = subject.act({"spec": controller.spec(), "proprioception": controller.proprioception()})
        if action.get("done"):
            print(f"done after {index} actions; {problems} problem actions")
            return
        grip = action.get("grippers", {}).get(getattr(subject, "arm", "right"))
        try:
            _cycles(action.get("duration_s"), controller.period)
        except ValueError as exc:
            print(f"[{index}] ACTION REJECTED: {exc}")
            problems += 1
            continue
        # Body joints (waist, head) commanded in the same action move along with the arm, and the
        # hand target is solved for their commanded angles, as in the controller.
        body = {name: float(np.clip(v, *controller.limits[name])) for name, v in action.get("joints", {}).items()}
        badr = np.array([m.jnt_qposadr[m.joint(n).id] for n in body], dtype=int)
        bstart, bgoal = d.qpos[badr].copy(), np.array(list(body.values()))
        start = d.qpos[qadr].copy()
        if "position" in action:
            try:
                goal = np.array(list(_joint_ik(env, arm, action, controller.limits, body).values()))
            except ValueError as exc:
                print(f"[{index}] IK FAILED at {np.round(subject.tcp, 3).tolist()}: {exc}")
                problems += 1
                continue
        else:
            goal = start.copy()        # hold, gripper or body-only action: the arm keeps its angles
        jump = np.abs(goal - start).max()
        seen = set()
        # Sample about every 0.05 rad of the largest joint motion (at least SAMPLES poses): six
        # samples over a 178-degree waist turn skipped the moment the idle elbow crossed a post.
        largest = max(jump, np.abs(bgoal - bstart).max() if len(badr) else 0.)
        samples = max(SAMPLES, int(np.ceil(largest / .05)))
        for k in range(1, samples + 1):
            d.qpos[qadr] = start + (goal - start) * k / samples
            if len(badr):
                d.qpos[badr] = bstart + (bgoal - bstart) * k / samples
            if held is not None:
                mujoco.mj_kinematics(m, d)
                d.qpos[tq:tq + 3] = d.xpos[tcp] + d.xmat[tcp].reshape(3, 3) @ held[0]
                q = np.empty(4)
                mujoco.mju_mulQuat(q, d.xquat[tcp], held[1])
                d.qpos[tq + 3:tq + 7] = q
            mujoco.mj_forward(m, d)
            seen |= contacts()
        if grip is not None and grip >= closure and held is None:
            # Whatever task object is between the fingers (multi-item tasks carry several in turn).
            names = list(env.task.half_extents)
            nearest = min(names, key=lambda n: np.linalg.norm(d.xpos[m.body(n).id] - d.xpos[tcp]))
            if np.linalg.norm(d.xpos[m.body(nearest).id] - d.xpos[tcp]) < .08:
                target = m.body(nearest).id
                tq = m.jnt_qposadr[m.body_jntadr[target]]
                rot = d.xmat[tcp].reshape(3, 3)
                inv = d.xquat[tcp].copy(); inv[1:] *= -1
                rel_q = np.empty(4); mujoco.mju_mulQuat(rel_q, inv, d.xquat[target])
                held = (rot.T @ (d.xpos[target] - d.xpos[tcp]), rel_q)
        elif grip is not None and grip < closure * .6 and held is not None:
            held = None
        flags = []
        if jump > JUMP_RAD:
            flags.append(f"JOINT JUMP {jump:.2f} rad")
        if seen:
            flags.append("contacts " + "; ".join(f"{w}:{a}x{b}({dist}mm)" for w, a, b, dist in sorted(seen)[:4]))
        if flags:
            problems += 1
            print(f"[{index}] tcp={np.round(subject.tcp, 3).tolist()} grip={grip} " + " | ".join(flags))
    print(f"stopped after {args.max} actions; {problems} problem actions")


if __name__ == "__main__":
    main()
