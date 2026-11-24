"""Run a scripted solution up to decision K, then report a joint's actuator state and all contacts
touching the robot or a held object: why did a joint stall?

    python -m tools.replay_probe tasks/store_restock_v1 --init shelf_02 --until 14 --joint leg_joint4
"""

import argparse
from pathlib import Path

import numpy as np

from rrl.sim.control import Controller
from rrl.sim.env import Env
from rrl.subjects.loader import subject_factory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--init", required=True)
    parser.add_argument("--until", type=int, required=True)
    parser.add_argument("--joint", default="leg_joint4")
    parser.add_argument("--subject", default="solutions.yaml#reference")
    args = parser.parse_args()
    env = Env(args.task)
    env.reset(args.init)
    m, d = env.model, env.data
    subject = subject_factory(args.task, args.subject)()
    subject.bind(env)
    subject.reset(np.random.default_rng(0))
    ctrl = Controller(env, subject.control_mode)
    for k in range(args.until):
        action = subject.act({"spec": ctrl.spec(), "proprioception": ctrl.proprioception()})
        result = ctrl.execute(action)
        print(f"[{k}] ok={result['ok']} {result.get('error', '')[:50]}  {args.joint}={d.joint(args.joint).qpos[0]:+.3f}")
    aid = m.actuator(args.joint).id
    print(f"{args.joint}: q={d.joint(args.joint).qpos[0]:+.3f} ctrl={d.ctrl[aid]:+.3f} "
          f"force={d.actuator_force[aid]:+.1f} (range {m.actuator_forcerange[aid].tolist()}) "
          f"bias={d.qfrc_bias[m.jnt_dofadr[m.joint(args.joint).id]]:+.1f}")
    robot_root = m.body_rootid[m.body(env.robot["base_body"]).id]
    for c in d.contact[:d.ncon]:
        b = [m.geom_bodyid[g] for g in c.geom]
        if any(m.body_rootid[x] == robot_root for x in b) and not all(m.body_rootid[x] == robot_root for x in b):
            print(f"contact {m.geom(c.geom[0]).name or m.body(b[0]).name} x {m.geom(c.geom[1]).name or m.body(b[1]).name} "
                  f"dist {c.dist * 1000:+.1f} mm")


if __name__ == "__main__":
    main()
