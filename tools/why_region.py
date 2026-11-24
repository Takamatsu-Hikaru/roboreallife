"""Why is an inside_region condition false? Compare the object's envelope with the region per axis.

    python -m tools.why_region <episode_dir> --task tasks/store_restock_v1 [--condition inside] [--time 20]
"""

import argparse
import json
from pathlib import Path

from rrl.judge.predicates import world_half_extents
from rrl.task import load_task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--condition", default="inside")
    parser.add_argument("--time", type=float, default=None, help="frame at this sim time (default: last)")
    args = parser.parse_args()
    frames = []
    header = None
    with open(args.episode / "trace.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "header":
                header = row
            elif row["type"] == "frame":
                frames.append(row)
    task = load_task(args.task, verify_basis=False).for_state(header["init_state"])
    cond = task.conditions[args.condition]
    obj = task.target if cond.params["object"] == "$target" else cond.params["object"]
    region = task.regions[cond.params["region"]]
    frame = frames[-1] if args.time is None else min(frames, key=lambda f: abs(f["sim_time"] - args.time))
    body = frame["objects"][obj]
    half = world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))
    print(f"{obj} at t={frame['sim_time']}: pos={[round(v, 4) for v in body['pos']]} envelope half={[round(v, 4) for v in half]}")
    for axis, lo, hi, c, h in zip("xyz", region["min"], region["max"], body["pos"], half):
        low_gap, high_gap = (c - h) - lo, hi - (c + h)
        flag = "" if low_gap >= 0 and high_gap >= 0 else "  <-- outside"
        print(f"  {axis}: region [{lo:+.4f}, {hi:+.4f}]  object [{c - h:+.4f}, {c + h:+.4f}]  "
              f"margins {low_gap * 1000:+.1f} / {high_gap * 1000:+.1f} mm{flag}")


if __name__ == "__main__":
    main()
