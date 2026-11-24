"""Print the target's pose, grip, contacts and any disturbed objects along a trace (debugging aid).

    python -m tools.trace_summary out/runs/x/.../trace.jsonl --object drink_01 [--rows 40]
"""

import argparse
import json
import math
from pathlib import Path


def tilt_deg(q):
    w, x, y, z = q
    n = math.sqrt(w*w + x*x + y*y + z*z)
    x, y = x / n, y / n
    return math.degrees(math.acos(max(-1., min(1., 1 - 2*(x*x + y*y)))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--object", required=True)
    parser.add_argument("--rows", type=int, default=40)
    parser.add_argument("--moved", type=float, default=.02)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.trace.read_text(encoding="utf-8").splitlines()]
    frames = [r for r in rows if "objects" in r]
    first = frames[0]["objects"]
    step, previous = max(1, len(frames) // args.rows), None
    for i, f in enumerate(frames):
        o, hold = f["objects"][args.object], args.object in f["holding"]
        if i % step == 0 or hold != previous or i == len(frames) - 1:
            moved = [k for k, v in f["objects"].items()
                     if k != args.object and math.dist(v["pos"], first[k]["pos"]) > args.moved]
            touching = sorted({b if a == args.object else a for a, b in f["contacts"] if args.object in (a, b)})
            print(f"t={f['sim_time']:6.2f} hold={int(hold)} pos={[round(v, 3) for v in o['pos']]} "
                  f"tilt={tilt_deg(o['quat']):5.1f} touching={touching} moved={moved[:4]}")
        previous = hold


if __name__ == "__main__":
    main()
