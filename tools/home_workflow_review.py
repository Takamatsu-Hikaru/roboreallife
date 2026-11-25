"""Read actual decision images and contacts from a household benchmark run."""

import argparse
import json
from pathlib import Path
import shutil

from PIL import Image

from rrl.subjects.home_workflow import cue_counts, decode
from rrl.trace import read_trace


def summarize(trace_path, output):
    trace = read_trace(trace_path)
    parent = trace_path.parent
    images = []
    for decision in trace.decisions:
        observation = decision["input"]
        if "head" not in observation["image_cameras"]:
            continue
        index = observation["image_cameras"].index("head")
        path = parent / observation["images"][index]
        with Image.open(path) as image:
            rgb = image.convert("RGB")
            route = decode(rgb)
            scores = cue_counts(rgb)
        images.append((decision["index"], decision["sim_time"], route, scores, path))
    if not images:
        raise ValueError(f"{trace_path}: no head images")
    verdict = json.loads((parent / "online-verdict.json").read_text(encoding="utf-8"))
    observed = next((row for row in images if row[2] is not None), None)
    start_held = next((row["sim_time"] for row in trace.frames if row["holding"]), None)
    first_support = next((row["sim_time"] for row in trace.frames
                          if not row["holding"] and any(any(name.startswith("tray_") for name in pair)
                                                        for pair in row["contacts"])), None)
    head_keys = ("head_initial", "head_cue", "head_last")
    selected = (images[0], observed, images[-1])
    for label, row in zip(head_keys, selected):
        if row:
            shutil.copyfile(row[-1], output / f"{parent.name}-{label}.png")
    return dict(episode=parent.name, subject=trace.header["subject"], initial_cue=images[0][2],
                initial_color_pixels=images[0][3], first_cue_decision=observed[0] if observed else None,
                first_cue_time_s=observed[1] if observed else None, route=observed[2] if observed else None,
                first_grasp_s=start_held, first_support_s=first_support,
                sim_s=trace.frames[-1]["sim_time"], decisions=len(trace.decisions),
                reason=verdict["reason"], success=verdict["success"],
                failed=[key for key, state in verdict["conditions"].items() if not state["at_end"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    paths = [path for root in args.runs for path in sorted(root.rglob("trace.jsonl"))]
    if not paths:
        parser.error("no trace.jsonl files found")
    results = [summarize(path, args.output) for path in paths]
    (args.output / "observations.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for row in results:
        print(row)


if __name__ == "__main__":
    main()
