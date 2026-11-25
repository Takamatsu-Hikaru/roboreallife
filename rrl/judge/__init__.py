"""Score observations in simulation order. No predicate can read live engine state."""

from decimal import Decimal
from typing import TYPE_CHECKING

from rrl.schema import check
from rrl.trace import Trace
from .predicates import PREDICATES
from .termination import stopping_rule

if TYPE_CHECKING:
    from rrl.task import Task

# 2.1: grasp gaps < 0.1 s debounced; cylinder envelopes; upright predicate
# 2.2: per-init-state bindings ($target, $<region>); tasks without bindings score exactly as in 2.1
# 2.5: never_held (protected items must never be grasped); existing predicates unchanged
# 2.6: never_touched, max_rise, yaw_near_start, in_region_at_grasp; recorder touched_by_robot
# 2.6.1: lifted_by_hands debounced like a grasp (0.1 s); never_touched refuses traces lacking touched_by_robot
# 2.7.0: moved_at_grasp (a blocker was moved before the target was first held)
# 2.7.1: stays_once_placed (an item let go in a region must not leave it again)
# 2.7.2: placed_in_order uses recorded support contacts and releases for workflows
JUDGE_VERSION = "2.7.2"


def judge(task: "Task", trace: Trace, overrides: dict | None = None) -> dict:
    h = trace.header
    check((h["task_id"], h["task_version"]) == (task.id, task.version), "task identity/version mismatch")
    check(h["init_state"] in task.init_states, "undeclared init_state")
    check(h["control_mode"] in task.control_modes, "control mode unavailable for task")
    recorded_hold = task.hold_s
    task = task.for_state(h["init_state"])
    if overrides:
        task = task.overridden(overrides)
    expected_hash = task.init_states[h["init_state"]]
    wrong_layout = expected_hash is not None and h.get("init_state_hash", expected_hash) != expected_hash
    if wrong_layout:
        # Reset failed before the task began. The other layout may contain different objects.
        trace = Trace(h, [], [], trace.end)
    frames = trace.frames
    if frames:
        check(frames[0]["objects"].keys() == task.half_extents.keys(), "frame/task object set mismatch")
    streams, conditions = {}, {}
    for name, condition in task.conditions.items():
        params = dict(condition.params)
        if params.get("object") == "$target":
            params["object"] = task.target
        streams[name] = PREDICATES[condition.kind][0](trace, task, params)
        conditions[name] = dict(ever=False, first_time=None, evidence_frame=None, at_end=False)

    start = first = confirmed = None
    stage_frames = []
    longest = Decimal(0)
    minimum = Decimal(str(task.hold_s))
    for i, frame in enumerate(frames):
        t = frame["sim_time"]
        for name, stream in streams.items():
            result = conditions[name]
            result["at_end"] = next(stream)
            if result["at_end"] and not result["ever"]:
                result.update(ever=True, first_time=t, evidence_frame=i)
        while len(stage_frames) < len(task.stages) and conditions[task.stages[len(stage_frames)]]["at_end"]:
            stage_frames.append(i)
        if all(conditions[name]["at_end"] for name in task.required):
            if start is None:
                start = i
            duration = Decimal(str(t)) - Decimal(str(frames[start]["sim_time"]))
            longest = max(longest, duration)
            if first is None and duration >= minimum:
                first, confirmed = start, i
        else:
            start = None

    return _verdict(task, trace, conditions, stage_frames, first, confirmed, longest,
                    recorded_hold, wrong_layout, overrides)


def _verdict(task, trace, conditions, stage_frames, first, confirmed, longest,
             recorded_hold, wrong_layout=False, overrides=None):
    """Format the evidence and apply the common budget/declaration precedence."""
    outcome = stopping_rule(trace, confirmed, task.budget, recorded_hold)
    end = trace.end or {}
    fault_kind = end.get("fault_kind") or outcome.get("fault_kind")
    mismatches = [d["index"] for d in trace.decisions if d["input"]["instruction"] != task.instruction]
    if wrong_layout:
        fault_kind = "sim"
    elif mismatches and fault_kind is None:
        fault_kind = "infra"
    if fault_kind:
        outcome.update(reason="fault", budget_limits=[])
    success = outcome["reason"] == "success"
    stage = sum(i <= outcome["stop_frame"] for i in stage_frames) if task.stages else None
    return {"judge_version": JUDGE_VERSION, "episode_id": trace.header["episode_id"], "target": task.target,
            "overrides": dict(overrides or {}), "valid": fault_kind is None, "success": success,
            "success_time": trace.frames[confirmed]["sim_time"] if success else None,
            "success_once": confirmed is not None, "success_at_end": all(conditions[n]["at_end"] for n in task.required),
            "fault_kind": fault_kind, "input_mismatch_decisions": mismatches, "stage_reached": stage,
            **outcome, "conditions": conditions,
            "hold": {"start_frame": first, "confirmed_frame": confirmed, "longest_s": float(longest)}}
