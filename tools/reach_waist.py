"""Which hand targets can the right arm reach with the waist turned to a side? (IK only, no physics)

    python -m tools.reach_waist tasks/store_restock_v1
Prints a table: side, level height, X along the corridor -> reachable / IK failure.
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
    parser.add_argument("--waist", type=float, default=1.55)
    parser.add_argument("--xs", default="-.26,-.13,0,.13,.26", help="X positions along the corridor")
    args = parser.parse_args()
    xs = [float(v) for v in args.xs.split(",")]
    env = Env(args.task)
    env.reset(next(iter(env.task.init_states)))
    limits = Controller(env, "ee_position").limits
    arm = env.robot["arms"]["right"]
    r = env.scene.get("restock", {})
    edge = r.get("edge_m", .475)
    base = env.data.body(env.robot["base_body"])
    inverse = base.xquat.copy()
    inverse[1:] *= -1
    rows = []
    # Stock side (+Y): grasp a bottle's middle in the front row; lane side (-Y): loading end.
    for side, waist, yaw, y, heights in (
            ("stock", +args.waist, 90, edge + .055, [.56 + .10, .90 + .10, 1.24 + .10]),
            ("lanes", -args.waist, -90, -edge - .05, [.80 + .13, 1.08 + .13, 1.36 + .13])):
        world_q = np.array([np.cos(np.radians(yaw) / 2), 0, 0, np.sin(np.radians(yaw) / 2)])
        q = np.empty(4)
        mujoco.mju_mulQuat(q, inverse, world_q)      # world yaw -> base frame, as CartesianScript.move
        for z in heights:
            cells = []
            for x in xs:
                for standoff in (0., .08):   # at the target, and backed off toward the corridor
                    world = np.array([x, y - np.sign(y) * standoff, z])
                    local = base.xmat.reshape(3, 3).T @ (world - base.xpos)
                    target = {"position": local.tolist(), "quat": q.tolist()}
                    try:
                        _joint_ik(env, arm, target, limits, {"leg_joint4": waist})
                        cells.append("ok")
                    except ValueError:
                        cells.append("--")
            rows.append((side, z, cells))
    print(f"waist {args.waist}  side z(m) | x = {' '.join(f'{x:+.2f}' for x in xs)}  (target / backed off 8 cm)")
    for side, z, cells in rows:
        print(f"{side:6s} {z:.2f}  " + "  ".join(f"{a}/{b}" for a, b in zip(cells[::2], cells[1::2])))


if __name__ == "__main__":
    main()
