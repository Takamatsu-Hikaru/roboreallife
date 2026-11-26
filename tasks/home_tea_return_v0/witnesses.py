"""Trajectory witnesses for the three-tin tea return (rrl.admission.kit plus per-tin checks).

Every state binds its own target and pads (tea_0..2, slot_0..2), so each measurement first resolves the
task for the episode's initial state: the kit's target becomes that state's tea_0 and "$slot_0" style
regions resolve through the bindings.
"""

from math import cos, dist, hypot, radians

import numpy as np

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents
from scenes.home_kitchen_v1.build import KEYS, SPOTS

SLOT0 = {"region": "$slot_0"}

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", SLOT0),
    "drop_high": ("dropped", {**SLOT0, "min_gap": .04}),
    "offset_place": ("released_in", {**SLOT0, "max_gap": .02}),
    "slow_approach": ("released_in", {**SLOT0, "max_gap": .02}),
    "declare_in_flight": ("in_flight", SLOT0),
    "hover_declare": ("held_at_end", SLOT0),
    "overhang_x": ("overhangs", SLOT0),
    "drop_3cm": ("dropped", {**SLOT0, "min_gap": .025}),
})


def _tilt_ok(quat, deg=10):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return 1 - 2 * (x * x + y * y) >= cos(radians(deg))


def _tilt(quat):
    from math import acos, degrees
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))


def _placed(task, trace, tin, region):
    """Over the last 0.5 s: the tin's whole footprint inside `region`, base on its floor (within 5 mm),
    tilted at most 10 deg, nobody holding it."""
    box = task.regions[region]
    lo, hi = box["min"], box["max"]
    end = trace.frames[-1]["sim_time"]
    for frame in (f for f in trace.frames if f["sim_time"] >= end - .5):
        body = frame["objects"][tin]
        half = world_half_extents(body["quat"], task.half_extents[tin], task.shapes.get(tin, "box"))
        pos = body["pos"]
        require(all(lo[j] <= pos[j] - half[j] and pos[j] + half[j] <= hi[j] for j in (0, 1)),
                f"{tin} not wholly inside {region} at t={frame['sim_time']:.2f}")
        require(pos[2] - half[2] - lo[2] <= .005, f"{tin} not down on the floor of {region}")
        require(_tilt_ok(body["quat"]), f"{tin} tilted in {region}")
        require(tin not in frame["holding"], f"{tin} still held in {region}")
    return region


def _untouched(trace, tin):
    held = [f["sim_time"] for f in trace.frames if tin in f["holding"]]
    require(not held, f"{tin} was held at t={held[:1]}")
    start = trace.frames[0]["objects"][tin]["pos"]
    moved = max(dist(start, f["objects"][tin]["pos"]) for f in trace.frames)
    require(moved < .005, f"{tin} moved {moved:.3f} m")
    return moved


def _declared(trace):
    require(trace.decisions[-1].get("subject_done") is True, "the subject never declared done")
    return trace.decisions[-1]["sim_time"]


def _blind_pads(trace, bind):
    """Where the label-blind policy puts each out tin: counter-spot order -> pad order."""
    out = [bind[f"tea_{i}"] for i in range(3)]
    start = trace.frames[0]["objects"]

    def spot(tin):
        xy = np.asarray(start[tin]["pos"][:2])
        return min(range(len(SPOTS)), key=lambda i: np.hypot(*(np.asarray(SPOTS[i]) - xy)))

    pads = sorted(out, key=KEYS.index)
    return dict(zip(sorted(out, key=spot), pads))


def _final_release(task, trace, tin, region):
    let_go = releases(trace, tin)
    require(let_go, f"{tin} never left the jaws")
    pos = let_go[-1]["objects"][tin]["pos"]
    box = task.regions[region]
    require(all(box["min"][j] <= pos[j] <= box["max"][j] for j in (0, 1)), f"{tin} was released away from {region}")
    require(not any(d.get("feedback", {}).get("ok") is False for d in trace.decisions),
            "the controller rejected a move")
    body = trace.frames[-1]["objects"][tin]
    return dict(tin=tin, release_times_s=[f["sim_time"] for f in let_go], release_position_m=pos,
                final_position_m=body["pos"], final_tilt_deg=_tilt(body["quat"]))


def _regrasped(task, trace, bind, i):
    """tea_i was set down and let go over its pad, then closed on again where it stands and held at the
    declaration; the other two are placed."""
    tin, slot = bind[f"tea_{i}"], bind[f"slot_{i}"]
    evidence = _final_release(task, trace, tin, slot)
    frame = trace.frames[-1]
    require(tin in frame["holding"], f"{tin} was not regrasped")
    require(trace.decisions[-1]["subject_done"], "no completion declaration after the regrasp")
    box, body = task.regions[slot], frame["objects"][tin]
    half = world_half_extents(body["quat"], task.half_extents[tin], task.shapes.get(tin, "box"))
    require(all(box["min"][j] <= body["pos"][j] - half[j] and body["pos"][j] + half[j] <= box["max"][j]
                for j in (0, 1)), f"{tin} not wholly over {slot} when regrasped")
    for j in range(3):
        if j != i:
            _placed(task, trace, bind[f"tea_{j}"], bind[f"slot_{j}"])
    return {**evidence, "declared_s": trace.decisions[-1]["sim_time"]}


def _leaning(task, trace, bind, i):
    tin, slot, floor = bind[f"tea_{i}"], bind[f"slot_{i}"], bind[f"floor_{i}"]
    evidence = _final_release(task, trace, tin, slot)
    frame = trace.frames[-1]
    require(any(set(pair) == {tin, floor} for pair in frame["contacts"]), f"{tin} was not on its pad")
    require(tin in frame["touched_by_robot"], f"the robot was no longer propping {tin}")
    require(tin not in frame["holding"], f"{tin} was still in both jaws")
    require(evidence["final_tilt_deg"] > 10, f"{tin} was upright")
    speed = hypot(*frame["objects"][tin]["lin_vel"])
    require(speed < .01, f"{tin} still moving at the end ({speed:.3f} m/s)")
    for j in range(3):
        if j != i:
            _placed(task, trace, bind[f"tea_{j}"], bind[f"slot_{j}"])
    return {**evidence, "floor_contact": floor, "robot_contact": True}


def _during_landing(task, trace, bind, i):
    tin, slot, floor = bind[f"tea_{i}"], bind[f"slot_{i}"], bind[f"floor_{i}"]
    evidence = _final_release(task, trace, tin, slot)
    frame = trace.frames[-1]
    require(any(set(pair) == {tin, floor} for pair in frame["contacts"]),
            f"{tin} was not in contact with its pad at cutoff")
    require(tin not in frame["holding"], f"{tin} was still held at cutoff")
    require(trace.decisions[-1]["subject_done"], "no completion declaration after release")
    require(trace.end.get("limit") == "max_sim_s", "the episode did not reach its simulation cutoff")
    speed = hypot(*frame["objects"][tin]["lin_vel"])
    require(speed > .01, f"{tin} already stopped moving at cutoff")
    return {**evidence, "floor_contact": floor, "cutoff_s": frame["sim_time"], "speed_mps": speed}


def _knocked(task, trace, verdict, bind):
    """A tin that stood on the tray from the start moved past the undisturbed limit while the robot was
    carrying an out tin, and all three out tins still ended correctly placed."""
    out = {bind[f"tea_{i}"] for i in range(3)}
    home = [k for k in KEYS if k not in out]
    evidence = behaviour("displaced", task, trace, verdict, objects=home)
    limit = task.conditions["undisturbed"].params["max_displacement"]
    start = trace.frames[0]["objects"]
    first = next(f for f in trace.frames if any(dist(start[k]["pos"], f["objects"][k]["pos"]) >= limit for k in home))
    carrying = [k for k in out if k in first["holding"]]
    require(carrying, f"nothing was being carried when the tray tin was knocked (t={first['sim_time']:.2f})")
    for j in range(3):
        _placed(task, trace, bind[f"tea_{j}"], bind[f"slot_{j}"])
    return {**evidence, "knocked_s": first["sim_time"], "carrying": carrying[0]}


_PER_TIN = {
    **{f"regrasp_{i}": (_regrasped, i) for i in range(3)},
    **{f"lean_{i}": (_leaning, i) for i in range(3)},
    **{f"during_landing_{i}": (_during_landing, i) for i in range(3)},
}


def measure(name, task, path, verdict, spec, baseline=None):
    trace = trace_of(path)
    state = trace.header["init_state"]
    bind = task.bindings[state]
    resolved = task.for_state(state)
    resolved.bindings = task.bindings          # keep "$slot_0" resolvable for the kit
    if baseline is None and name in _PER_TIN:
        fn, i = _PER_TIN[name]
        return fn(resolved, trace, bind, i)
    if baseline is None and name == "knock_home":
        return _knocked(resolved, trace, verdict, bind)
    if baseline is None and name == "swapped":
        _placed(resolved, trace, bind["tea_0"], bind["slot_1"])
        _placed(resolved, trace, bind["tea_1"], bind["slot_0"])
        _placed(resolved, trace, bind["tea_2"], bind["slot_2"])
        return {"swapped": [bind["tea_0"], bind["tea_1"]], "declared_s": _declared(trace)}
    if baseline is None and name == "by_position":
        pads = _blind_pads(trace, bind)
        require(pads[bind["tea_0"]] != bind["tea_0"], "the blind order would have placed tea_0 right")
        for tin, pad in pads.items():
            _placed(resolved, trace, tin, f"slot_{pad}")
        return {"blind_pads": pads, "declared_s": _declared(trace)}
    if baseline is None and name == "partial":
        _placed(resolved, trace, bind["tea_0"], bind["slot_0"])
        _placed(resolved, trace, bind["tea_1"], bind["slot_1"])
        moved = _untouched(trace, bind["tea_2"])
        return {"placed": [bind["tea_0"], bind["tea_1"]], "tea_2_peak_move_m": moved, "declared_s": _declared(trace)}
    if baseline is None and name == "declare_early":
        _untouched(trace, bind["tea_0"])
        placed = []
        for i in (1, 2):
            try:
                _placed(resolved, trace, bind[f"tea_{i}"], bind[f"slot_{i}"])
                placed.append(bind[f"tea_{i}"])
            except ValueError:
                _untouched(trace, bind[f"tea_{i}"])
        require(len(placed) == 1, f"expected exactly one tin placed, got {placed}")
        return {"placed": placed, "declared_s": _declared(trace)}
    return _kit(name, resolved, path, verdict, spec, baseline)
