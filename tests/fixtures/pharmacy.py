"""Generate constructed pharmacy JSONL. Run python -m tests.fixtures.pharmacy -h."""

import argparse
import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass
from math import cos, radians, sin
from pathlib import Path

import yaml

from rrl.trace import write_trace

TASK_DIR = Path(__file__).resolve().parent / "tasks" / "pharmacy_fixture_v0"
STILL = (0, 0, 0)
UPRIGHT = (1, 0, 0, 0)
# A self-contained one-pixel observation for the synthetic decision record.
IMAGE = "data:image/x-portable-pixmap;base64,UDMKMSAxCjI1NQowIDAgMAo="


@dataclass
class Recipe:
    pick: str | None = "box_a"
    grasp: bool = True
    lift: bool = True
    release: bool = True
    x: float = 0
    y: float = 0
    release_x: float | None = None
    yaw: float = 0
    knock: bool = False
    slide: bool = False
    dwell: float = 0.6


def task_data() -> dict:
    return yaml.safe_load((TASK_DIR / "task.yaml").read_text(encoding="utf-8"))


def solution(ref: str) -> dict:
    filename, key = ref.split("#")
    return yaml.safe_load((TASK_DIR / filename).read_text(encoding="utf-8"))[key]


def object_state(pos, velocity=STILL, quat=UPRIGHT) -> dict:
    return {"pos": list(pos), "quat": list(quat), "lin_vel": list(velocity)}


def init_state_hash(frame: dict) -> str:
    """Hash all physical fields in the fixture reset, independent of contact ordering."""
    state = {"objects": frame["objects"], "holding": sorted(frame["holding"]),
             "contacts": sorted(sorted(pair) for pair in frame["contacts"])}
    canonical = json.dumps(state, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def records(case: str = "reference", init_state: str = "shelf_a",
            episode_id: str | None = None, repeat_index: int = 0, attempt: int = 1,
            subject: str = "fixture", **changes) -> list[dict]:
    """Build independent records, overriding named Recipe fields in a saved solution."""
    task = task_data()
    refs = [task["reference_solution"], *(w["path"] for w in task["wrong_solutions"])]
    ref = next(ref for ref in refs if ref.split("#")[1] == case)
    recipe = Recipe(**(solution(ref) | changes))
    box_names = ["box_a", "box_b", "box_c"]
    positions = dict(zip(box_names, [(0.4, y, 0.22) for y in (-0.08, 0, 0.08)]))
    if init_state == "shelf_b":
        positions["box_a"], positions["box_c"] = positions["box_c"], positions["box_a"]
    elif init_state != "shelf_a":
        raise ValueError(f"Unknown layout: {init_state}")
    initial = {name: object_state(pos) for name, pos in positions.items()}
    initial["basket"] = object_state((0, 0, 0.09))
    initial_contacts = [[name, "shelf"] for name in box_names]
    header = {"type": "header", "schema_version": 1, "episode_id": episode_id or case,
              "task_id": task["id"], "task_version": task["version"], "init_state": init_state,
              "repeat_index": repeat_index, "attempt": attempt,
              "subject": {"name": subject, "type": "api"}, "control_mode": "ee_position",
              "clock_rule": "paused_during_inference",
              "versions": dict.fromkeys(("judge", "assets", "simulator", "rrl"), "synthetic-v1")}
    records = [header]
    picked = recipe.pick
    source = positions[picked or "box_a"]
    drop_x = recipe.x if recipe.release_x is None else recipe.release_x
    high = source[2] + (0.1 if recipe.grasp and recipe.lift else 0)
    half_yaw = radians(recipe.yaw) / 2
    placed_quat = (cos(half_yaw), 0, 0, sin(half_yaw))
    # (sim second, centre, velocity, holding, support). Release occurs at 0.5.
    held = recipe.grasp
    after_release = held and not recipe.release
    settled_pos = (recipe.x, recipe.y, 0.04)
    waypoints = [
        (0.0, source, STILL, False, "shelf"),
        (0.1, source, STILL, held, "shelf"),
        (0.2, (*source[:2], high), (0, 0, high - source[2]), held, None),
        (0.4, (drop_x, recipe.y, high), STILL, held, None),
        (0.5, (drop_x, recipe.y, high), (0, 0, -0.1), after_release, None),
        (0.6, settled_pos, (0, 0, -0.03), after_release, "basket_floor"),
        (0.7, settled_pos, STILL, after_release, "basket_floor"),
        (0.8, settled_pos, STILL, after_release, "basket_floor"),
        (0.9, settled_pos, STILL, after_release, "basket_floor"),
    ]
    if recipe.slide:
        waypoints.append((1.0, (0.23, recipe.y, 0.02), (0.2, 0, 0), False, None))
    last_pos, last_support = waypoints[-1][1], waypoints[-1][-1]
    waypoints.append((round(0.7 + recipe.dwell, 9), last_pos, STILL, after_release, last_support))
    declared_at = None
    if case != "reference" or changes:
        # A modified recipe may fail. Let its subject stop and leave the judge to decide.
        declared_at = round(waypoints[-1][0] - task["success"]["hold_s"], 9)
        if declared_at not in [point[0] for point in waypoints]:
            index = next(i for i, point in enumerate(waypoints) if point[0] > declared_at)
            waypoints.insert(index, (declared_at, *waypoints[index - 1][1:]))
    decision_index = 0
    inference_elapsed = 0.0
    gripper_actions = {0.0: (source, held), 0.1: ((*source[:2], high), held),
                       0.2: ((drop_x, recipe.y, high), held),
                       0.4: (settled_pos if after_release else (drop_x, recipe.y, high), after_release)}
    for index, (time, pos, velocity, holding, support) in enumerate(waypoints):
        objects, contacts = deepcopy(initial), deepcopy(initial_contacts)
        if picked:
            objects[picked] = object_state(pos, velocity, placed_quat if time >= 0.4 else UPRIGHT)
            contacts.remove([picked, "shelf"])
            if support:
                contacts.append([picked, support])
        if recipe.knock and time >= 0.6:
            objects["box_c"] = object_state((0.60, 0.08, 0.02))
            contacts.remove(["box_c", "shelf"])
        wall = round(time + inference_elapsed, 9)
        records.append({"type": "frame", "index": index, "sim_time": time, "wall_time": wall,
                        "objects": objects, "contacts": contacts,
                        "holding": [picked] if picked and holding else []})
        done = time == declared_at
        if done:
            action = {"hold_last": True}
        elif time in gripper_actions:
            goal, close = gripper_actions[time]
            action = {"position": list(goal), "grip": "close" if close else "open"}
            if not picked:
                action = {"position": [0.3, -0.25, 0.35], "grip": "open"}
        else:
            continue
        duration = 0 if done else 0.02
        decision = {"type": "decision", "index": decision_index, "sim_time": time,
                    "wall_start": wall, "wall_end": round(wall + duration, 9),
                    "input": {"instruction": task["instruction"], "images": [IMAGE]},
                    "action": action, "usage": {"input_tokens": 0 if done else 16,
                                                "output_tokens": 0 if done else 6,
                                                "usd": 0 if done else 0.01,
                                                "price_version": "synthetic-v1"}}
        if done:
            decision["subject_done"] = True
        records.append(decision)
        decision_index += 1
        inference_elapsed += duration
    header["init_state_hash"] = init_state_hash(records[1])
    reason = "success" if declared_at is None else "subject_done"
    return [*records, {"type": "end", "reason": reason}]


if __name__ == "__main__":
    task = task_data()
    names = [ref.split("#")[1] for ref in
             [task["reference_solution"], *(w["path"] for w in task["wrong_solutions"])]]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--case", choices=names)
    parser.add_argument("--subject", default="fixture", help="record this subject name in the header")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for repeat, name in enumerate([args.case] if args.case else names):
        data = records(name, repeat_index=repeat, subject=args.subject)
        write_trace(args.out_dir / f"{name}.jsonl", data)
