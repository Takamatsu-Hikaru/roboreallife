"""Reusable trajectory witnesses for task admission.

A task's witnesses.py declares, per subject, which physical behaviour its trajectory must show, and
exports `measure = make_measure(BEHAVIOURS, region=..., surface=...)`. Each behaviour checks the
actual trace (not just which judge conditions failed), so a wrong solution that silently did
something else -- e.g. an arm target out of reach, the whole action rejected and the hands never
opening -- is reported instead of passing because its expected conditions happened to fail.

Behaviours (keyword arguments in brackets):
    complete                      success at the end, the target was held, the subject declared done
    idle                          never touched the target and never got past stage 0
    held_at_end [region]          target still in the jaws at the end (optionally over `region`)
    released_in [region, max_gap] last release over the region; optional: base at most max_gap above
                                  the region floor (a set-down)
    released_outside [region]     last release with the target's centre outside the region (x/y)
    dropped [region, min_gap]     last release over the region with the base at least min_gap above
                                  its floor
    declared_holding              last decision declares done while the target is still held
    delivered_other [object, ignore] judging the trace with `object` as target meets every required
                                  condition (except undisturbed and `ignore`): it delivered the wrong item
    untouched [objects]           none of `objects` ever moved more than 5 mm
    displaced [objects, ignore]   one of `objects` moved further than the undisturbed limit while
                                  everything else required (except undisturbed and `ignore`) holds at the end
    still_until_grasp [objects]   none of `objects` moved 5 mm before the target was first held
    declared                      the last decision declares done
    placed [objects]              each {object: region} ends wholly inside its region, released, upright
A subject's entry may also be a list of (kind, kwargs); all of them must hold.
    in_flight                     done declared while the target is airborne over the region
    overhangs [region]            released; at the end its centre is over the region but its footprint
                                  sticks out past an edge by more than 5 mm
Variant metrics: final_xy_m, first_hold_s, release_yaw_rad, release_xy_m.
"""

from functools import lru_cache
from math import atan2, cos, dist, hypot, pi, radians

from rrl.judge import judge
from rrl.judge.predicates import world_half_extents
from rrl.trace import read_trace


def require(ok, message):
    if not ok:
        raise ValueError(message)


@lru_cache(maxsize=32)
def trace_of(path):
    trace = read_trace(path)
    require(bool(trace.frames and trace.decisions), f"no executed actions: {trace.end}")
    return trace


def releases(trace, obj):
    """Frames at which the target leaves the jaws (raw, not debounced)."""
    return [f for p, f in zip(trace.frames, trace.frames[1:]) if obj in p["holding"] and obj not in f["holding"]]


def _xy_in(pos, region):
    lo, hi = region["min"], region["max"]
    return lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1]


def _base(task, obj, body):
    return body["pos"][2] - world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))[2]


def _yaw(quat):
    w, x, y, z = quat
    return atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def behaviour(kind, task, trace, verdict, region=None, **kw):
    obj = task.target
    if region and region.startswith("$"):
        # Per-state binding (e.g. $dest): resolve it for the episode's initial state.
        region = task.bindings[trace.header["init_state"]][region[1:]]
    frames = trace.frames
    last = frames[-1]
    held = [f for f in frames if obj in f["holding"]]
    rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
    evidence = {"rejected_decisions": rejected}
    region_box = task.regions[region] if region else None
    if kind == "complete":
        require(verdict["success_at_end"] and held and trace.decisions[-1]["subject_done"], "incomplete task")
        require(not rejected, f"controller rejected decisions {rejected}")
    elif kind == "idle":
        require(not held and verdict["stage_reached"] == 0, "the idle subject touched the target")
    elif kind == "held_at_end":
        require(obj in last["holding"], "target not held at the end")
        if region_box:
            require(_xy_in(last["objects"][obj]["pos"], region_box), "target not held over the region")
        evidence["held_position_m"] = last["objects"][obj]["pos"]
    elif kind in ("released_in", "released_outside", "dropped"):
        let_go = releases(trace, obj)
        require(held and let_go, "the target was never grasped and released")
        body = let_go[-1]["objects"][obj]
        base, floor = _base(task, obj, body), region_box["min"][2]
        evidence.update(release_position_m=body["pos"], release_gap_m=base - floor)
        if kind == "released_outside":
            require(not _xy_in(body["pos"], region_box), "released over the region")
        else:
            require(_xy_in(body["pos"], region_box), "released outside the region")
            if kind == "dropped":
                require(base - floor >= kw["min_gap"], f"released only {base - floor:.3f} m above the floor")
            elif "max_gap" in kw:
                require(base - floor <= kw["max_gap"], f"released {base - floor:.3f} m above the floor")
    elif kind == "declared_holding":
        require(trace.decisions[-1]["subject_done"] and obj in last["holding"], "not declared while holding")
        evidence["declared_s"] = trace.decisions[-1]["sim_time"]
    elif kind == "untouched":
        first = frames[0]
        moved = {n: max(dist(first["objects"][n]["pos"], f["objects"][n]["pos"]) for f in frames) for n in kw["objects"]}
        require(max(moved.values()) < .005, f"expected untouched, moved {moved}")
        evidence["peak_displacement_m"] = moved
    elif kind == "delivered_other":
        other = judge(task, trace, {"target": kw["object"]})
        skip = {"undisturbed", *kw.get("ignore", ())}
        missing = [k for k in task.required if k not in skip and not other["conditions"][k]["at_end"]]
        require(not missing, f"{kw['object']} was not delivered: {missing}")
        evidence["delivered"] = kw["object"]
    elif kind == "displaced":
        limit = task.conditions["undisturbed"].params["max_displacement"] if "undisturbed" in task.conditions \
            else kw["limit"]
        first = frames[0]
        peaks = {n: max(dist(first["objects"][n]["pos"], f["objects"][n]["pos"]) for f in frames)
                 for n in kw["objects"]}
        require(max(peaks.values()) >= limit, f"nothing moved past {limit} m: {peaks}")
        evidence["peak_displacement_m"] = peaks
        # As documented: everything else required still holds at the end, so the displacement is the
        # one thing wrong (independent review: only the peak was checked).
        skip = {"undisturbed", *kw.get("ignore", ())}
        missing = [k for k in task.required if k not in skip and not verdict["conditions"][k]["at_end"]]
        require(not missing, f"besides the displacement, also unmet at the end: {missing}")
    elif kind == "still_until_grasp":
        # None of `objects` moved 5 mm before the target was first held: nothing was pushed or cleared
        # out of the way first (e.g. a "skip the push" wrong solution).
        first_hold = next((f["sim_time"] for f in frames if obj in f["holding"]), None)
        require(first_hold is not None, "the target was never held")
        start = frames[0]["objects"]
        moved = {n: max(dist(start[n]["pos"], f["objects"][n]["pos"]) for f in frames if f["sim_time"] <= first_hold)
                 for n in kw["objects"]}
        require(max(moved.values()) < .005, f"moved before the target was taken: {moved}")
        evidence.update(first_hold_s=first_hold, moved_before_m=moved)
    elif kind == "declared":
        require(trace.decisions[-1].get("subject_done") is True, "the subject never declared done")
        evidence["declared_s"] = trace.decisions[-1]["sim_time"]
    elif kind == "placed":
        # Each {object: region} ends wholly inside its region, released and upright (10 deg).
        for name, reg in kw["objects"].items():
            box = task.regions[reg]
            body = last["objects"][name]
            half = world_half_extents(body["quat"], task.half_extents[name], task.shapes.get(name, "box"))
            require(all(box["min"][j] <= body["pos"][j] - half[j] and body["pos"][j] + half[j] <= box["max"][j]
                        for j in (0, 1, 2)), f"{name} not wholly inside {reg} at the end")
            require(name not in last["holding"], f"{name} still held at the end")
            w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
            require(1 - 2 * (x * x + y * y) >= cos(radians(10)), f"{name} tipped over in {reg}")
        evidence["placed"] = dict(kw["objects"])
    elif kind == "in_flight":
        done = trace.decisions[-1]
        require(done["subject_done"], "no declaration")
        frame = next(f for f in reversed(frames) if f["sim_time"] <= done["sim_time"])
        body = frame["objects"][obj]
        gap = _base(task, obj, body) - region_box["min"][2]
        # Not yet resting on its support (the opening jaws may still brush it).
        require(gap > .005, f"target already down at declaration (gap {gap:.3f} m)")
        evidence.update(declared_s=done["sim_time"], gap_at_declaration_m=gap)
    elif kind == "overhangs":
        let_go = releases(trace, obj)
        require(held and let_go, "the target was never grasped and released")
        body = last["objects"][obj]
        half = world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))
        lo, hi = region_box["min"], region_box["max"]
        out = max(max(lo[j] - (body["pos"][j] - half[j]), (body["pos"][j] + half[j]) - hi[j]) for j in (0, 1))
        require(_xy_in(body["pos"], region_box) and out > .005,
                f"target does not hang over the region edge (overhang {out:.3f} m)")
        evidence.update(final_position_m=body["pos"], overhang_m=out)
    else:
        raise ValueError(f"unknown behaviour {kind}")
    return evidence


@lru_cache(maxsize=64)
def _values(path, obj):
    trace = trace_of(path)
    let_go = releases(trace, obj)
    release = let_go[-1]["objects"][obj] if let_go else trace.frames[-1]["objects"][obj]
    return {"final_xy_m": trace.frames[-1]["objects"][obj]["pos"][:2],
            "release_xy_m": release["pos"][:2],
            "release_yaw_rad": _yaw(release["quat"]),
            "first_hold_s": next((f["sim_time"] for f in trace.frames if obj in f["holding"]), float("nan"))}


def make_measure(behaviours):
    """behaviours: {subject name: (kind, {keyword arguments})}."""
    def measure(name, task, path, verdict, spec, baseline=None):
        if baseline is not None:
            a, b = (_values(p, task.target)[spec["metric"]] for p in (baseline, path))
            if spec["metric"] in ("final_xy_m", "release_xy_m"):
                delta = dist(a, b)
            elif spec["metric"] == "release_yaw_rad":
                delta = abs((b - a + pi) % (2 * pi) - pi)
            else:
                delta = abs(b - a)
            return dict(reference_value=a, variant_value=b, delta=delta)
        require(name in behaviours, f"no declared behaviour for {name}")
        spec_ = behaviours[name]
        # A list of (kind, kwargs) means every one of them must hold (e.g. declared + placed + untouched:
        # "stocked two of three, then declared done").
        evidence = {}
        for kind, kwargs in (spec_ if isinstance(spec_, list) else [spec_]):
            evidence.update(behaviour(kind, task, trace_of(path), verdict, **kwargs))
        return evidence
    return measure
