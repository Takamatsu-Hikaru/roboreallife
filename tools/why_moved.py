"""Which task objects moved between the first and last frame of an episode (largest first)?

    python -m tools.why_moved <episode_dir> [--min 0.02]
"""

import argparse
import json
from math import dist
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--min", type=float, default=.02)
    args = parser.parse_args()
    first = last = None
    with open(args.episode / "trace.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "frame":
                first = first or row
                last = row
    moved = sorted(((dist(first["objects"][k]["pos"], v["pos"]), k, first["objects"][k]["pos"], v["pos"])
                    for k, v in last["objects"].items()), reverse=True)
    for d, name, a, b in moved:
        if d >= args.min:
            print(f"{name:14s} moved {d * 1000:6.1f} mm  {[round(x, 3) for x in a]} -> {[round(x, 3) for x in b]}")


if __name__ == "__main__":
    main()
