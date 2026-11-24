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
    parser.add_argument("--events", action="store_true",
                        help="only grasp/release changes, first tilt > 20 deg and first speed > 1 m/s")
    args = parser.parse_args()
    if args.events:
        return events(args)
    obj = args.object or json.loads((args.episode / "online-verdict.json").read_text())["target"]
    n = 0
    with open(args.episode / "trace.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "decision" and args.start <= row["sim_time"] <= args.stop:
                joints = row["input"].get("proprioception", {}).get("joints", {})
                body = " ".join(f"{k}={joints[k]:+.3f}" for k in ("leg_joint4", "head_joint2") if k in joints)
                fb = row["input"].get("feedback") or {}
                print(f"  -- decision {row['index']} at {row['sim_time']:.2f} [{body}] last_ok={fb.get('ok')} "
                      f"{fb.get('error', '')[:40]}: {json.dumps(row['action'])[:90]}")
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


def events(args):
    obj = args.object or json.loads((args.episode / "online-verdict.json").read_text())["target"]
    held, tilted, fast, last_decision = None, False, False, None
    with open(args.episode / "trace.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "decision":
                last_decision = (row["index"], json.dumps(row["action"])[:70])
            if row["type"] != "frame":
                continue
            o = row["objects"][obj]
            w, x, y, z = o["quat"]
            tilt = degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))
            speed = sum(v * v for v in o["lin_vel"]) ** .5
            now = obj in row["holding"]
            note = []
            if now != held:
                note.append("grasped" if now else "released")
                held = now
            if tilt > 20 and not tilted:
                note.append(f"tilt {tilt:.0f} deg")
                tilted = True
            if speed > 1 and not fast:
                note.append(f"speed {speed:.1f} m/s")
                fast = True
            if note:
                print(f"{row['sim_time']:7.3f} {', '.join(note):28s} pos=({o['pos'][0]:+.3f},{o['pos'][1]:+.3f},{o['pos'][2]:.3f}) "
                      f"after decision {last_decision}")


if __name__ == "__main__":
    main()
