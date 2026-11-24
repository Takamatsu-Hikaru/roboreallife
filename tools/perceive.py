"""Report-only check: can a subject see the target in its own camera at every initial state?

For each initial state, render the subject's cameras with MuJoCo segmentation and measure how much
of the target is visible: pixel count, on-screen box, and the share of its unoccluded silhouette.
This never blocks admission (user decision D19); it flags tasks where the image, not the skill,
would decide the outcome.

    python tools/perceive.py tasks/store_restock_v0 [-o out/perceive/store_restock_v0.json]
"""

import argparse
import json
from pathlib import Path

import mujoco
import numpy as np

from rrl.sim.env import Env

# Rough legibility heuristic for printed names: Chinese glyphs need ~12 px of height and a
# product name on the pack front is about a fifth of the pack height.
LEGIBLE_TARGET_HEIGHT_PX = 60


def target_mask(renderer, env, camera, bodies):
    renderer.update_scene(env.data, camera=camera)
    seg = renderer.render()
    geom_ids = seg[..., 0]
    is_geom = seg[..., 1] == int(mujoco.mjtObj.mjOBJ_GEOM)
    owner = np.full(geom_ids.shape, -1)
    owner[is_geom] = env.model.geom_bodyid[geom_ids[is_geom]]
    return np.isin(owner, bodies)


def measure(env, init_state, cameras):
    env.reset(init_state)
    m = env.model
    target = m.body(env.task.target).id
    row = {"init_state": init_state, "cameras": {}}
    for name in cameras:
        config = env.scene["cameras"][name]
        renderer = mujoco.Renderer(m, height=config["height"], width=config["width"])
        renderer.enable_segmentation_rendering()
        visible = target_mask(renderer, env, name, [target])
        # Unoccluded silhouette: hide every other body's visual geoms by moving them to a hidden group.
        saved = m.geom_group.copy()
        others = (m.geom_bodyid != target) & (m.geom_group < 3)
        m.geom_group[others] = 5
        silhouette = target_mask(renderer, env, name, [target])
        m.geom_group[:] = saved
        renderer.close()
        ys, xs = np.nonzero(visible)
        box = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None
        height = box[3] - box[1] + 1 if box else 0
        full = int(silhouette.sum())
        row["cameras"][name] = {
            "visible_px": int(visible.sum()), "silhouette_px": full,
            "visible_share": round(float(visible.sum()) / full, 3) if full else 0.0,
            "box_xyxy": box, "box_height_px": height,
            "legible_name_likely": bool(height >= LEGIBLE_TARGET_HEIGHT_PX and full and visible.sum() / full > .6),
        }
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", type=Path)
    parser.add_argument("-o", "--out", type=Path)
    parser.add_argument("--cameras", nargs="*", default=["head"])
    args = parser.parse_args()
    env = Env(args.task)
    rows = [measure(env, init, args.cameras) for init in env.task.init_states]
    summary = {name: {"min_visible_share": min(r["cameras"][name]["visible_share"] for r in rows),
                      "min_box_height_px": min(r["cameras"][name]["box_height_px"] for r in rows),
                      "states_legible": sum(bool(r["cameras"][name]["legible_name_likely"]) for r in rows),
                      "states": len(rows)} for name in args.cameras}
    report = {"task": env.task.id, "target": env.task.target, "blocking": False, "summary": summary, "states": rows}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
