"""Print one object's position, tilt from vertical, speed and held flag over a time window of a trace.

    python -m tools.trace_object <episode_dir> [--object stock_02] [--from 12] [--to 18] [--every 5]
"""

import argparse
import json
from math import acos, degrees
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=Path)
    parser.add_argument("--object")
    parser.add_argument("--from", dest="start", type=float, default=0.)
    parser.add_argument("--to", dest="stop", type=float, default=1e9)
    parser.add_argument("--every", type=int, default=5)
    args = parser.parse_args()
    obj = args.object or json.loads((args.episode / "online-verdict.json").read_text())["target"]
    n = 0
    with open(args.episode / "trace.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "decision" and args.start <= row["sim_time"] <= args.stop:
                print(f"  -- decision {row['index']} at {row['sim_time']:.2f}: {json.dumps(row['action'])[:110]}")
            if row["type"] != "frame" or not args.start <= row["sim_time"] <= args.stop:
                continue
            n += 1
            if n % args.every:
                continue
            o = row["objects"][obj]
            w, x, y, z = o["quat"]
            tilt = degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))
            speed = sum(v * v for v in o["lin_vel"]) ** .5
            print(f"{row['sim_time']:7.3f} pos=({o['pos'][0]:+.3f},{o['pos'][1]:+.3f},{o['pos'][2]:.3f}) "
                  f"tilt={tilt:5.1f} speed={speed:.3f} held={obj in row['holding']}")


if __name__ == "__main__":
    main()
