"""Run a task's reference until it first holds the target, then freeze the arm and measure the grip:
contact points between the target and the robot, their normal forces, and how far the object slips
during a still hold.

    python -m tools.grip_probe tasks/store_restock_v0 [--init tray_01] [--hold 2.0]
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.control import Controller
from rrl.sim.env import Env
from rrl.subjects.loader import subject_factory


def grip_contacts(m, d, target, base):
    rows = []
    force = np.zeros(6)
    for i, c in enumerate(d.contact[:d.ncon]):
        b1, b2 = m.geom_bodyid[c.geom[0]], m.geom_bodyid[c.geom[1]]
        if target not in (b1, b2):
            continue
        other = c.geom[1] if b1 == target else c.geom[0]
        if m.body_rootid[m.geom_bodyid[other]] != base:
            continue
        mujoco.mj_contactForce(m, d, i, force)
        rows.append((m.geom(other).name, round(float(force[0]), 2), round(float(c.dist) * 1000, 2), c.pos.round(4).tolist()))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--init")
    parser.add_argument("--hold", type=float, default=2.0)
    args = parser.parse_args()
    env = Env(args.task)
    init = args.init or next(iter(env.task.init_states))
    env.reset(init)
    m, d = env.model, env.data
    target, base = m.body(env.task.target).id, m.body(env.robot["base_body"]).id
    subject = subject_factory(args.task, "solutions.yaml#reference")()
    subject.bind(env)
    subject.reset(np.random.default_rng(0))
    controller = Controller(env, subject.control_mode)
    gripper = env.robot["arms"]["right"]["gripper"]["actuator"]
    for step in range(40):
        action = subject.act({"spec": controller.spec(), "proprioception": controller.proprioception()})
        if action.get("done"):
            print("reference finished before holding")
            return
        controller.execute(action)
        rows = grip_contacts(m, d, target, base)
        fingers = {r[0].split("_link")[0] for r in rows}
        if action.get("grippers", {}).get("right", 0) >= getattr(subject, "closure", 1) and len(rows) >= 2:
            break
    print(f"after action {step}: gripper ctrl={d.actuator(gripper).ctrl[0]:.3f} "
          f"force={d.actuator(gripper).force[0]:.2f} (forcerange {m.actuator(gripper).forcerange.tolist()})")
    for row in grip_contacts(m, d, target, base):
        print("  contact", row)
    start = d.body(env.task.target).xpos.copy()
    rel0 = d.body(env.task.target).xpos - d.body(env.robot["arms"]["right"]["tcp"]).xpos
    # Lift the object 3 cm through the episode controller, then hold still.
    tcp = d.body(env.robot["arms"]["right"]["tcp"]).xpos.copy()
    for _ in range(int(args.hold / m.opt.timestep)):
        env.step()
    rel1 = d.body(env.task.target).xpos - d.body(env.robot["arms"]["right"]["tcp"]).xpos
    print(f"still hold {args.hold}s: object moved {np.linalg.norm(d.body(env.task.target).xpos - start)*1000:.1f} mm, "
          f"relative to TCP {np.linalg.norm(rel1 - rel0)*1000:.1f} mm; TCP moved {np.linalg.norm(d.body(env.robot['arms']['right']['tcp']).xpos - tcp)*1000:.1f} mm")
    total = sum(r[1] for r in grip_contacts(m, d, target, base))
    print(f"sum of normal forces {total:.1f} N; weight {m.body_subtreemass[target]*9.81:.2f} N")


if __name__ == "__main__":
    main()
