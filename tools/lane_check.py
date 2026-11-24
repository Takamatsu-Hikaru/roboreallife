"""Gravity-lane physics in a built scene (docs/scene-store-spec.md section 5).

1. After reset, every dynamic bottle stays put for 3 s (no creeping, no toppling).
2. A bottle set upright at the loading end of each work lane slides down to the queue, arrives
   upright and comes to rest. Reports the arrival time, final tilt and gap to the queue.

    python -m tools.lane_check tasks/store_restock_v1 [--bottle stock_02]
"""

import argparse
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.env import Env


def tilt_deg(quat):
    w, x, y, z = quat / np.linalg.norm(quat)
    return np.degrees(np.arccos(np.clip(1 - 2 * (x * x + y * y), -1, 1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--bottle", default=None, help="dynamic bottle to drop into the lanes (default: target)")
    args = parser.parse_args()
    env = Env(args.task)
    state = next(iter(env.task.init_states))
    env.reset(state)
    m, d = env.model, env.data
    names = list(env.task.half_extents)
    ids = [m.body(n).id for n in names]
    start = d.xpos[ids].copy()
    for _ in range(int(3 / m.opt.timestep)):
        env.step()
    moved = np.linalg.norm(d.xpos[ids] - start, axis=1)
    tilts = [tilt_deg(d.xquat[i]) for i in ids]
    worst = int(np.argmax(moved))
    print(f"[1] rest 3 s: largest drift {moved.max()*1000:.1f} mm ({names[worst]}), largest tilt {max(tilts):.1f} deg "
          f"-> {'OK' if moved.max() < .002 and max(tilts) < 12 else 'BAD'}")

    r = env.scene["restock"]
    bottle = args.bottle or env.task.target
    joint = m.body(bottle).jntadr[0]
    adr, dof = m.jnt_qposadr[joint], m.jnt_dofadr[joint]
    half = env.task.half_extents[bottle][2]
    slope = np.radians(r["slope_deg"])
    lanes = sorted({int(n.split("_")[1]) for n in names if n.startswith(f"l{r['work_level']}_")})
    for lane in lanes:
        env.reset(state)
        x = next(d.xpos[m.body(n).id][0] for n in names if n.startswith(f"l{r['work_level']}_{lane}_"))
        queue = [d.xpos[m.body(n).id] for n in names if n.startswith(f"l{r['work_level']}_{lane}_")]
        last_y = max(p[1] for p in queue)                     # the queue's back end (toward the corridor)
        # Upright (world vertical), base 5 cm into the loading end, 3 mm above the shelf there.
        y = -r["edge_m"] - .05
        z = r["lane_back_z_m"] - .05 * np.tan(slope) + half + .003
        d.qpos[adr:adr + 3] = (x, y, z)
        d.qpos[adr + 3:adr + 7] = (np.cos(np.pi / 4), 0, 0, -np.sin(np.pi / 4))
        d.qvel[dof:dof + 6] = 0
        mujoco.mj_forward(m, d)
        body = m.body(bottle).id
        arrived, max_tilt = None, 0.
        for i in range(int(4 / m.opt.timestep)):
            env.step()
            max_tilt = max(max_tilt, tilt_deg(d.xquat[body]))
            if arrived is None and i > 50 and np.linalg.norm(d.qvel[dof:dof + 3]) < .01:
                arrived = (i + 1) * m.opt.timestep
        gap = (d.xpos[body][1] - last_y) - 2 * .0325      # the new bottle ends up behind the queue (+Y)
        ok = arrived is not None and tilt_deg(d.xquat[body]) < 12 and abs(gap) < .02
        print(f"[2] lane {lane}: at rest after {arrived if arrived is None else round(arrived, 2)} s, "
              f"max tilt {max_tilt:.1f} deg, final tilt {tilt_deg(d.xquat[body]):.1f}, gap to queue {gap*1000:+.0f} mm "
              f"-> {'OK' if ok else 'BAD'}")


if __name__ == "__main__":
    main()
