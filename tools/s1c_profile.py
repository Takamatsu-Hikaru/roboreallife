"""Profile a complete pharmacy reference episode using either online scoring implementation."""

import argparse
import hashlib
import json
from pathlib import Path

from rrl.judge import judge
from rrl.task import load_task
from rrl.trace import read_trace


def signature(trace):
    """Fingerprint the actions and sampled physics, excluding wall clocks and file paths."""
    physics, actions = hashlib.sha256(), hashlib.sha256()
    for frame in trace.frames:
        record = {k: v for k, v in frame.items() if k != "wall_time"}
        physics.update(json.dumps(record, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    for decision in trace.decisions:
        record = [decision["sim_time"], decision["action"]]
        actions.update(json.dumps(record, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    return {"physics_sha256": physics.hexdigest(), "actions_sha256": actions.hexdigest()}


def main():
    from rrl.runner import run_episode
    from tasks.pharmacy_pick_v0.reference import Reference

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--judge-mode", choices=("prefix", "incremental"), required=True)
    parser.add_argument("--init-state", default="shelf_01")
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    task = Path("tasks/pharmacy_pick_v0")
    path = run_episode(task, Reference(), args.init_state, 0, args.o / args.judge_mode,
                       judge_mode=args.judge_mode)
    verdict = json.loads(path.with_name("online-verdict.json").read_text(encoding="utf-8"))
    trace = read_trace(path)
    offline = judge(load_task(task), trace)
    if verdict != offline or not verdict["success"]:
        raise ValueError(f"{path}: invalid profile: {verdict}")
    print(path)
    path.with_name("signature.json").write_text(json.dumps(signature(trace), indent=2), encoding="utf-8")
    print(path.with_name("timing.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
