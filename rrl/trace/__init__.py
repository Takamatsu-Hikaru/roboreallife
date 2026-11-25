"""Version 1 episode JSONL. All returned records retain their extension fields."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from rrl.schema import CONTROL_MODES, check, integer, mapping, number, string, strings, vector


@dataclass
class Trace:
    header: dict
    frames: list[dict]
    decisions: list[dict]
    end: dict | None = None   # In-memory prefixes have no end record.


def _header(row: dict) -> None:
    check(integer(row["schema_version"], "schema_version") == 1, "unsupported schema_version")
    for key in ("episode_id", "task_id", "task_version", "init_state"):
        string(row[key], key)
    subject = mapping(row["subject"], "subject")
    string(subject["name"], "subject.name")
    check(subject["type"] in ("policy", "harness", "api", "scripted"), "unknown subject.type")
    if subject["type"] == "scripted":
        check(subject.get("privileged") is True, "scripted subject requires privileged: true")
    check(row["control_mode"] in CONTROL_MODES, "unknown control_mode")
    check(row["clock_rule"] == "paused_during_inference", "unknown clock_rule")
    versions = mapping(row["versions"], "versions")
    for key in ("judge", "assets", "simulator", "rrl"):
        string(versions[key], f"versions.{key}")
    if "repeat_index" in row:
        integer(row["repeat_index"], "repeat_index")
    if "attempt" in row:
        attempt = integer(row["attempt"], "attempt")
        check(attempt >= 1, "attempt must start at 1")
        check(attempt == 1 or "repeat_index" in row, "retry requires repeat_index")
    if "init_state_hash" in row:
        string(row["init_state_hash"], "init_state_hash")


def _frame(row: dict) -> None:
    objects = mapping(row["objects"], "objects")
    check(bool(objects), "empty objects")
    for name, state in objects.items():
        string(name, "object name")
        mapping(state, name)
        vector(state["pos"], 3, f"{name}.pos")
        vector(state["lin_vel"], 3, f"{name}.lin_vel")
        quat = vector(state["quat"], 4, f"{name}.quat")
        check(abs(math.hypot(*quat) - 1) <= 1e-6, f"{name}.quat must be a unit quaternion")
    holding = strings(row["holding"], "holding")
    check(set(holding) <= objects.keys() and len(holding) == len(set(holding)), "invalid holding")
    # Optional (traces since judge 2.4.0): which arms hold each held object.
    if "holding_by" in row:
        by = mapping(row["holding_by"], "holding_by")
        check(set(by) == set(holding), "holding_by must list exactly the held objects")
        for name, arms in by.items():
            check(bool(strings(arms, f"holding_by.{name}")), f"holding_by.{name}: no arm")
    # Optional (traces since judge 2.6.0): task objects touching any robot body.
    if "touched_by_robot" in row:
        touched = strings(row["touched_by_robot"], "touched_by_robot")
        check(set(touched) <= objects.keys() and len(touched) == len(set(touched)), "invalid touched_by_robot")
    check(isinstance(row["contacts"], list), "contacts must be a list")
    for pair in row["contacts"]:
        names = strings(pair, "contact pair")
        check(len(names) == 2 and names[0] != names[1], "expected two distinct contact names")


def _decision(row: dict, index: int) -> None:
    check(integer(row["index"], "index") == index, f"expected decision index {index}")
    observation = mapping(row["input"], "input")
    string(observation["instruction"], "input.instruction")
    strings(observation["images"], "input.images")
    check(row["action"] is not None, "action is null")
    if "subject_done" in row:
        check(type(row["subject_done"]) is bool, "subject_done must be boolean")
    if row["usage"] is not None:
        usage = mapping(row["usage"], "usage")
        for key in ("input_tokens", "output_tokens"):
            integer(usage[key], f"usage.{key}")
        check(number(usage["usd"], "usage.usd") >= 0, "negative usage.usd")
        string(usage["price_version"], "usage.price_version")


def _end(row: dict, has_frames: bool) -> None:
    reason = row["reason"]
    check(reason in ("success", "subject_done", "budget_exhausted", "fault"), "unknown end.reason")
    if "limit" in row:
        check(reason == "budget_exhausted" and row["limit"] in
              ("max_sim_s", "max_decisions", "max_cost_usd"), "invalid end.limit")
    if reason == "fault":
        check(row["fault_kind"] in ("sim", "judge", "infra", "subject_crash"), "unknown fault_kind")
    else:
        check(has_frames, "episode ended without an observation frame")
        check("fault_kind" not in row, "fault_kind requires reason=fault")


def _finite(token: str) -> float:
    value = float(token)
    check(math.isfinite(value), "non-finite JSON number")
    return value


def _unique_keys(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def read_trace(path: str | Path) -> Trace:
    """Validate the entire file, including ordering and inference-clock boundaries."""
    header, end = {}, {}
    frames, decisions = [], []
    last_wall = 0.0
    with Path(path).open(encoding="utf-8") as source:
        for line_no, line in enumerate(source, start=1):
            try:
                row = json.loads(line, object_pairs_hook=_unique_keys, parse_float=_finite, parse_constant=_finite)
                mapping(row, "record")
                kind = row["type"]
                check(not end, "record after end")
                if line_no == 1:
                    check(kind == "header", "expected header")
                    _header(row)
                    header = row
                elif kind == "frame":
                    _frame(row)
                    sim = number(row["sim_time"], "sim_time")
                    wall = number(row["wall_time"], "wall_time")
                    check(sim >= 0 and wall >= last_wall, "invalid frame clock")
                    if frames:
                        check(sim > frames[-1]["sim_time"], "frame sim_time must strictly increase")
                        check(row["objects"].keys() == frames[0]["objects"].keys(), "object set changed")
                        check(("index" in row) == ("index" in frames[0]), "inconsistent use of frame.index")
                    if "index" in row:
                        check(integer(row["index"], "frame.index") == len(frames),
                              f"expected frame index {len(frames)}")
                    frames.append(row)
                    last_wall = wall
                elif kind == "decision":
                    check(not decisions or not decisions[-1].get("subject_done"), "decision after subject_done")
                    _decision(row, len(decisions))
                    sim = number(row["sim_time"], "sim_time")
                    check(bool(frames) and sim == frames[-1]["sim_time"], "decision must reference latest frame time")
                    start = number(row["wall_start"], "wall_start")
                    finish = number(row["wall_end"], "wall_end")
                    check(last_wall <= start <= finish, "invalid decision clock")
                    decisions.append(row)
                    last_wall = finish
                elif kind == "end":
                    _end(row, bool(frames))
                    end = row
                else:
                    raise ValueError(f"unexpected record type {kind!r}")
            except (KeyError, ValueError, OverflowError) as exc:
                raise ValueError(f"{path}:{line_no}: {exc}") from exc
    check(bool(header) and bool(end), f"{path}: incomplete episode, expected header and end")
    return Trace(header, frames, decisions, end)


def write_trace(path: str | Path, records: Iterable[dict]) -> None:
    """Publish a complete validated file atomically, even for a single-use iterator."""
    path = Path(path)
    output = NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                                prefix=path.name + ".", suffix=".tmp", delete=False)
    staging = Path(output.name)
    try:
        with output:
            for row in records:
                output.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        read_trace(staging)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)
