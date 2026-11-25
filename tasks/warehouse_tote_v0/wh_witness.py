"""Warehouse trajectory witnesses on top of rrl.admission.kit, shared by the four warehouse tasks.

make_wh_measure(behaviours) works like kit.make_measure, but a subject's entries may also name one of
the kinds below. Each checks the physical trace, not which judge conditions failed:

    one_pinch_lift [min_rise]          before the second hand ever took hold, one hand alone had raised
                                       the target min_rise; no two-hand hold (debounced as the judge's
                                       lifted_by_hands) ever raised it min_rise
    bumped [object, max_peak]          the carried target touched `object`, which moved less than max_peak
    raised_other [object, min_rise]    `object` was held and lifted at least min_rise above its start
    held_other_at_end [object]         `object` is still in a hand at the end
    tilted_other_at_end [object, min_deg]  `object` ends tilted at least min_deg
    turned_other [object, min_deg]     `object` ends turned at least min_deg about the vertical, released
                                       and nearly flat (5 deg)
    inside_at_end [object, region]     `object`'s footprint ends wholly inside the region (x and y)
"""

from math import acos, atan2, degrees, dist, hypot, pi

from rrl.admission.kit import behaviour, make_measure, require, trace_of
from rrl.judge.predicates import GRIP_GAP_S, world_half_extents


def _unit(quat):
    n = hypot(*quat)
    return [v / n for v in quat]


def _tilt_deg(quat):
    w, x, y, z = _unit(quat)
    return degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))


def _yaw(quat):
    w, x, y, z = _unit(quat)
    return atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def one_pinch_lift(task, trace, verdict, min_rise=.03):
    obj, frames = task.target, trace.frames
    z0 = frames[0]["objects"][obj]["pos"][2]
    two = [i for i, f in enumerate(frames) if len(f.get("holding_by", {}).get(obj, [])) >= 2]
    require(two, "the second hand never took hold")
    before = frames[:two[0]]
    single = max((f["objects"][obj]["pos"][2] - z0 for f in before if len(f["holding_by"].get(obj, [])) == 1),
                 default=0.)
    require(single >= min_rise, f"one hand alone raised the target only {single:.3f} m")
    start = last = None
    rise = 0.
    for f in frames:
        z, t = f["objects"][obj]["pos"][2], f["sim_time"]
        if len(f.get("holding_by", {}).get(obj, [])) >= 2:
            start = z if start is None else start
            last = t
            rise = max(rise, z - start)
        elif start is not None and t - last >= GRIP_GAP_S:
            start = None
    require(rise < min_rise, f"a two-hand hold raised the target {rise:.3f} m")
    return {"one_hand_rise_m": single, "two_hand_rise_m": rise, "second_hand_s": frames[two[0]]["sim_time"]}


def bumped(task, trace, verdict, object, max_peak=.02):
    obj, frames = task.target, trace.frames
    hits = [f for f in frames if any(set(p) == {obj, object} for p in f["contacts"]) and obj in f["holding"]]
    require(hits, f"the carried target never touched {object}")
    start = frames[0]["objects"][object]["pos"]
    peak = max(dist(start, f["objects"][object]["pos"]) for f in frames)
    require(peak < max_peak, f"{object} was moved {peak:.3f} m, not just touched")
    return {"first_contact_s": hits[0]["sim_time"], "contact_frames": len(hits), f"{object}_peak_m": peak}


def raised_other(task, trace, verdict, object, min_rise):
    frames = trace.frames
    z0 = frames[0]["objects"][object]["pos"][2]
    held = [f for f in frames if object in f["holding"]]
    require(held, f"{object} was never held")
    rise = max(f["objects"][object]["pos"][2] - z0 for f in held)
    require(rise >= min_rise, f"{object} was lifted only {rise:.3f} m")
    return {f"{object}_held_from_s": held[0]["sim_time"], f"{object}_lift_m": rise}


def held_other_at_end(task, trace, verdict, object):
    last = trace.frames[-1]
    require(object in last["holding"], f"{object} is not held at the end")
    return {f"{object}_held_by_at_end": last["holding_by"].get(object)}


def tilted_other_at_end(task, trace, verdict, object, min_deg):
    tilt = _tilt_deg(trace.frames[-1]["objects"][object]["quat"])
    require(tilt >= min_deg, f"{object} ends tilted only {tilt:.1f} deg")
    return {f"{object}_tilt_at_end_deg": tilt}


def turned_other(task, trace, verdict, object, min_deg):
    first, last = trace.frames[0], trace.frames[-1]
    turn = degrees(abs((_yaw(last["objects"][object]["quat"]) - _yaw(first["objects"][object]["quat"]) + pi)
                       % (2 * pi) - pi))
    require(turn >= min_deg, f"{object} ends turned only {turn:.1f} deg")
    require(object not in last["holding"], f"{object} still held at the end")
    tilt = _tilt_deg(last["objects"][object]["quat"])
    require(tilt < 5, f"{object} ends tilted {tilt:.1f} deg")
    return {f"{object}_turn_deg": turn, f"{object}_tilt_at_end_deg": tilt}


def inside_at_end(task, trace, verdict, object, region):
    body = trace.frames[-1]["objects"][object]
    box = task.regions[region]
    half = world_half_extents(body["quat"], task.half_extents[object], task.shapes.get(object, "box"))
    require(all(box["min"][j] <= body["pos"][j] - half[j] and body["pos"][j] + half[j] <= box["max"][j]
                for j in (0, 1)), f"{object} not wholly over {region} at the end")
    return {f"{object}_end_m": body["pos"]}


CUSTOM = {f.__name__: f for f in (one_pinch_lift, bumped, raised_other, held_other_at_end, tilted_other_at_end,
                                  turned_other, inside_at_end)}


def make_wh_measure(behaviours):
    """behaviours: {subject: (kind, kwargs) or [(kind, kwargs), ...]}; kinds from the kit or CUSTOM."""
    kit = make_measure(behaviours)       # variants (baseline comparisons) go through the kit unchanged

    def measure(name, task, path, verdict, spec, baseline=None):
        if baseline is not None:
            return kit(name, task, path, verdict, spec, baseline)
        require(name in behaviours, f"no declared behaviour for {name}")
        entries = behaviours[name]
        evidence = {}
        for kind, kwargs in (entries if isinstance(entries, list) else [entries]):
            trace = trace_of(path)
            if kind in CUSTOM:
                evidence.update(CUSTOM[kind](task, trace, verdict, **kwargs))
            else:
                evidence.update(behaviour(kind, task, trace, verdict, **kwargs))
        return evidence
    return measure
