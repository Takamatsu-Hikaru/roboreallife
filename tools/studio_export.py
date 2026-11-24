"""Compact one episode for the studio's replay view (runs on Moore, standard library only).

Writes <episode>/replay.json: per decision the subject's images, action, feedback, usage and wall
time; per frame (every k-th) the target's position, whether it is held, and the moving objects. The
full trace stays on Moore; the studio pulls replay.json, timeline.json and the images.

    python3 studio_export.py /data/rrl/roboreallife/runs/store_v9/traces/<episode_id>
"""

import json
import sys
from pathlib import Path

MAX_SAMPLES = 600


def export(episode):
    episode = Path(episode)
    header, frames, decisions, end = None, [], [], None
    with open(episode / "trace.jsonl", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            kind = row["type"]
            if kind == "header":
                header = row
            elif kind == "frame":
                frames.append(row)
            elif kind == "decision":
                decisions.append(row)
            elif kind == "end":
                end = row
    verdict_path = episode / "online-verdict.json"
    verdict = json.loads(verdict_path.read_text(encoding="utf-8")) if verdict_path.exists() else {}
    target = verdict.get("target")
    step = max(1, len(frames) // MAX_SAMPLES)
    # Only objects that moved more than 2 mm during the episode (stocked shelves stay out).
    moving = set()
    if frames:
        first = frames[0]["objects"]
        for frame in frames:
            for name, obj in frame["objects"].items():
                if name not in moving and sum((a - b) ** 2 for a, b in zip(obj["pos"], first[name]["pos"])) > .002 ** 2:
                    moving.add(name)
    samples = []
    for frame in frames[::step] + ([frames[-1]] if frames and (len(frames) - 1) % step else []):
        objects = frame["objects"]
        samples.append(dict(i=frame["index"], t=frame["sim_time"],
                            target=objects.get(target, {}).get("pos"),
                            held=sorted({h["object"] if isinstance(h, dict) else h for h in frame.get("holding", [])}),
                            objects={k: [round(v, 4) for v in o["pos"]] for k, o in objects.items() if k in moving}))
    rows = []
    for d in decisions:
        inp = d["input"]
        rows.append(dict(index=d["index"], sim_time=d["sim_time"], action=d["action"], usage=d.get("usage"),
                         wall_s=round(d["wall_end"] - d["wall_start"], 4), done=d.get("subject_done", False),
                         feedback=inp.get("feedback"), images=dict(zip(inp.get("image_cameras", []), inp.get("images", []))),
                         grippers=inp.get("proprioception", {}).get("grippers")))
    replay = dict(episode_id=header["episode_id"], task_id=header["task_id"], task_version=header["task_version"],
                  init_state=header["init_state"], subject=header["subject"], control_mode=header["control_mode"],
                  versions=header["versions"], target=target, end=end, n_frames=len(frames), moving=sorted(moving),
                  decisions=rows, samples=samples)
    (episode / "replay.json").write_text(json.dumps(replay, ensure_ascii=False), encoding="utf-8")
    return episode / "replay.json"


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(export(path))
