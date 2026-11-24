"""When was each condition true? Intervals for the studio's episode replay.

Uses the same predicate streams as the judge, so the intervals agree with the verdict frame for
frame. Old runs can be backfilled:

    python -m rrl.judge.timeline runs/store_v9/traces --task tasks/store_restock_v0
"""

import argparse
import json
from pathlib import Path

from rrl.trace import read_trace
from . import JUDGE_VERSION
from .predicates import PREDICATES


def timeline(task, trace):
    task = task.for_state(trace.header["init_state"])
    streams = {}
    for name, condition in task.conditions.items():
        params = dict(condition.params)
        if params.get("object") == "$target":
            params["object"] = task.target
        streams[name] = PREDICATES[condition.kind][0](trace, task, params)
    intervals = {name: [] for name in streams}
    frames = trace.frames
    for i, frame in enumerate(frames):
        for name, stream in streams.items():
            value = next(stream)
            spans = intervals[name]
            if value and (not spans or spans[-1]["end_frame"] != i - 1):
                spans.append(dict(start_frame=i, end_frame=i, start_s=frame["sim_time"], end_s=frame["sim_time"]))
            elif value:
                spans[-1].update(end_frame=i, end_s=frame["sim_time"])
    return {"judge_version": JUDGE_VERSION, "episode_id": trace.header["episode_id"],
            "end_s": frames[-1]["sim_time"] if frames else 0., "required": list(task.required),
            "stages": list(task.stages), "conditions": intervals,
            "decisions": [dict(index=d["index"], sim_time=d.get("sim_time")) for d in trace.decisions]}


def write_timeline(task, trace, directory):
    path = Path(directory) / "timeline.json"
    path.write_text(json.dumps(timeline(task, trace), indent=1), encoding="utf-8")
    return path


def main():
    from rrl.task import load_task

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path, help="a traces directory, or one episode directory")
    parser.add_argument("--task", type=Path, required=True)
    args = parser.parse_args()
    task = load_task(args.task, verify_basis=False)
    episodes = [args.traces] if (args.traces / "trace.jsonl").exists() else sorted(p.parent for p in args.traces.glob("*/trace.jsonl"))
    for episode in episodes:
        write_timeline(task, read_trace(episode / "trace.jsonl"), episode)
    print(f"wrote {len(episodes)} timelines")


if __name__ == "__main__":
    main()
