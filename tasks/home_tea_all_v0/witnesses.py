"""Trajectory witnesses for home_tea_all_v0: what each subject must physically have done.

Bound names (tea_<i>, slot_<i>, floor_<i>) are resolved for the episode's initial state; the shared
behaviours in rrl.admission.kit act on the task target (tea_0 in the states admission runs them on).
"""

from math import acos, degrees, dist, hypot

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents

SLOT = {"region": "$slot_0"}

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", SLOT),
    "drop_high": ("dropped", {**SLOT, "min_gap": .04}),
    "offset_place": ("released_in", {**SLOT, "max_gap": .02}),
    "slow_approach": ("released_in", {**SLOT, "max_gap": .02}),
    "declare_in_flight": ("in_flight", SLOT),
    "hover_declare": ("held_at_end", SLOT),
    "overhang": ("overhangs", SLOT),
    "drop_3cm": ("dropped", {**SLOT, "min_gap": .025}),
})


def _bind(task, trace):
    return task.bindings[trace.header["init_state"]]


def _tins(task, trace):
    bind = _bind(task, trace)
    return [bind[f"tea_{i}"] for i in range(5)]


def _tilt(body):
    w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
    return degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))


def _no_rejections(trace):
    rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
    require(not rejected, f"controller rejected decisions {rejected}")


def _stocked(task, trace, tin, region_name):
    """Over the last 0.5 s: the tin's whole footprint inside the pad region, base down on the pad
    (within 5 mm), tilted at most 10 deg, nobody holding it."""
    region = task.regions[region_name]
    lo, hi = region["min"], region["max"]
    end = trace.frames[-1]["sim_time"]
    for frame in (f for f in trace.frames if f["sim_time"] >= end - .5):
        body = frame["objects"][tin]
        half = world_half_extents(body["quat"], task.half_extents[tin], task.shapes.get(tin, "box"))
        pos = body["pos"]
        require(all(lo[j] <= pos[j] - half[j] and pos[j] + half[j] <= hi[j] for j in (0, 1)),
                f"{tin} not wholly inside {region_name} at t={frame['sim_time']:.2f}")
        require(pos[2] - half[2] - lo[2] <= .005, f"{tin} not down on the floor of {region_name}")
        require(_tilt(body) <= 10, f"{tin} tilted in {region_name}")
        require(tin not in frame["holding"], f"{tin} still held in {region_name}")
    return True


def _untouched(trace, tins):
    start = trace.frames[0]["objects"]
    moved = {t: max(dist(start[t]["pos"], f["objects"][t]["pos"]) for f in trace.frames) for t in tins}
    held = [t for t in tins if any(t in f["holding"] for f in trace.frames)]
    require(not held, f"held: {held}")
    require(max(moved.values(), default=0.) < .005, f"moved: {moved}")
    return moved


def _declared(trace):
    require(trace.decisions[-1].get("subject_done") is True, "the subject never declared done")
    return trace.decisions[-1]["sim_time"]


def _swapped(task, trace):
    t = _tins(task, trace)
    _no_rejections(trace)
    _stocked(task, trace, t[0], f"slot_{t[1]}")
    _stocked(task, trace, t[1], f"slot_{t[0]}")
    for tin in t[2:]:
        _stocked(task, trace, tin, f"slot_{tin}")
    return {"swapped": t[:2], "own_pad": t[2:]}


def _by_position(task, trace):
    """Every tin on a pad, assigned by counter spot order -> empty pad order; tea_0 on a foreign pad."""
    t = _tins(task, trace)
    _no_rejections(trace)
    start = trace.frames[0]["objects"]
    # Counter spots (SPOTS in scenes/home_kitchen_v1/build.py) are numbered x-major (rows x .47 and
    # .545, 7.5 cm apart, jitter +-6 mm), then by y: sort by the snapped row, then y.
    by_spot = sorted(t, key=lambda k: (round(start[k]["pos"][0] / .075), start[k]["pos"][1]))
    mapping = dict(zip(by_spot, t))
    for tin, pad in mapping.items():
        _stocked(task, trace, tin, f"slot_{pad}")
    require(mapping[t[0]] != t[0], f"{t[0]} landed on its own pad")
    return {"pad_of": mapping}


def _partial(task, trace):
    t = _tins(task, trace)
    _no_rejections(trace)
    for tin in t[:4]:
        _stocked(task, trace, tin, f"slot_{tin}")
    moved = _untouched(trace, [t[4]])
    return {"stocked": t[:4], "left_on_counter": t[4], "peak_move_m": moved, "declared_s": _declared(trace)}


def _declare_early(task, trace):
    t = _tins(task, trace)
    _no_rejections(trace)
    placed = [tin for tin in t if any(tin in f["holding"] for f in trace.frames)]
    require(len(placed) == 1 and placed[0] != t[0], f"held tins: {placed}")
    _stocked(task, trace, placed[0], f"slot_{placed[0]}")
    moved = _untouched(trace, [tin for tin in t if tin != placed[0]])
    return {"stocked": placed, "untouched_m": moved, "declared_s": _declared(trace)}


def _probe_tin(task, trace, i):
    """The bound tin tea_<i>: its last release was over its own pad; no move was rejected."""
    bind = _bind(task, trace)
    tin, slot = bind[f"tea_{i}"], bind[f"slot_{i}"]
    region = task.regions[slot]
    let_go = releases(trace, tin)
    require(let_go, f"{tin} never left the jaws")
    pos = let_go[-1]["objects"][tin]["pos"]
    require(all(region["min"][j] <= pos[j] <= region["max"][j] for j in (0, 1)), f"{tin} was released away from {slot}")
    _no_rejections(trace)
    frame = trace.frames[-1]
    body = frame["objects"][tin]
    return tin, bind[f"floor_{i}"], frame, dict(tin=tin, release_times_s=[f["sim_time"] for f in let_go],
                                                release_position_m=pos, final_position_m=body["pos"],
                                                final_tilt_deg=_tilt(body))


def _regrasped(task, trace, i):
    tin, _, frame, evidence = _probe_tin(task, trace, i)
    require(tin in frame["holding"], f"{tin} was not regrasped")
    return {**evidence, "declared_s": _declared(trace)}


def _leaning(task, trace, i):
    tin, floor, frame, evidence = _probe_tin(task, trace, i)
    require(any(set(pair) == {tin, floor} for pair in frame["contacts"]), f"{tin} was not standing on {floor}")
    require(tin in frame["touched_by_robot"], f"the robot was no longer propping {tin}")
    require(tin not in frame["holding"], f"{tin} was still in both jaws")
    require(evidence["final_tilt_deg"] > 10, f"{tin} was upright")
    return {**evidence, "floor_contact": floor, "robot_contact": True}


def _during_landing(task, trace, i):
    tin, floor, frame, evidence = _probe_tin(task, trace, i)
    require(any(set(pair) == {tin, floor} for pair in frame["contacts"]), f"{tin} not on {floor} at cutoff")
    require(tin not in frame["holding"], f"{tin} was still held at cutoff")
    declared = _declared(trace)
    require(trace.end.get("limit") == "max_sim_s", "the episode did not reach its simulation cutoff")
    speed = hypot(*frame["objects"][tin]["lin_vel"])
    require(speed > .01, f"{tin} already stopped moving at cutoff")
    return {**evidence, "floor_contact": floor, "declared_s": declared, "cutoff_s": frame["sim_time"],
            "speed_mps": speed}


def _knocked(task, trace, verdict):
    movable = set(_tins(task, trace))
    home = [k for k in trace.frames[0]["objects"] if k not in movable]
    _no_rejections(trace)
    evidence = behaviour("displaced", task, trace, verdict, objects=home)
    end = trace.frames[-1]["objects"][home[0]]
    return {**evidence, "home_tin": home[0], "final_tilt_deg": _tilt(end), "final_position_m": end["pos"]}


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is None:
        if name == "swapped":
            return _swapped(task, trace_of(path))
        if name == "by_position":
            return _by_position(task, trace_of(path))
        if name == "partial":
            return _partial(task, trace_of(path))
        if name == "declare_early":
            return _declare_early(task, trace_of(path))
        if name == "knock_home":
            return _knocked(task, trace_of(path), verdict)
        kind, _, index = name.rpartition("_")
        if kind in ("regrasp", "lean", "landing") and index.isdigit():
            return {"regrasp": _regrasped, "lean": _leaning, "landing": _during_landing}[kind](
                task, trace_of(path), int(index))
    return _kit(name, task, path, verdict, spec, baseline)
