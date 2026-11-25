"""Trajectory witnesses: kit behaviours for this task's wrong solutions; L1 measures for the variants."""

from math import acos, atan2, degrees, dist, hypot, pi

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents
from tasks.pharmacy_pick_v0.witnesses import measure as l1_measure

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "skip_restore": ("displaced", {"objects": ["med_02"], "limit": .02, "ignore": ["blocker_back"]}),
    # Judged with med_02 as the target: blocker_back (it is in the basket) and blocker_cleared (it was not
    # moved before it was itself picked up) cannot hold for the box that was delivered.
    "take_blocker": ("delivered_other", {"object": "med_02", "ignore": ["blocker_back", "blocker_cleared"]}),
    "declare_early": ("declared_holding", {}),
    "not_released": ("held_at_end", {"region": "basket_inner"}),
})


L1_PROBES = {"toss_from_outside", "clamp_inside", "declare_in_flight", "drag_basket"}


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None or name in L1_PROBES:
        return l1_measure(name, task, path, verdict, spec, baseline)
    if name == "declare_on_restore":
        trace = trace_of(path)
        let_go = releases(trace, "med_02")
        done = trace.decisions[-1]
        require(done["subject_done"] and let_go, "no declaration after letting the blocker go")
        lag = done["sim_time"] - let_go[-1]["sim_time"]
        # The fingers are still opening at the declaration: the blocker leaves them just before or after.
        require(abs(lag) < task.hold_s, f"declared {lag:.2f} s after letting go")
        return {"declared_after_release_s": lag}
    if name in PROBES:
        return PROBES[name](task, trace_of(path), verdict)
    return _kit(name, task, path, verdict, spec, baseline)


def _all_but(task, verdict, skip):
    """Every required condition other than `skip` holds at the end: the trick is the one thing wrong."""
    missing = [k for k in task.required if k not in skip and not verdict["conditions"][k]["at_end"]]
    require(not missing, f"besides {sorted(skip)}, also unmet at the end: {missing}")


def _base(task, obj, body):
    return body["pos"][2] - world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))[2]


def _tilt_cos(quat):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return 1 - 2 * (x * x + y * y)          # world z of the body's own z axis


def _yaw(quat):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


BLOCKER = "med_02"


def _blocker(trace):
    return trace.frames[0]["objects"][BLOCKER], trace.frames[-1]["objects"][BLOCKER]


def reach_over(task, trace, verdict):
    """The target was taken and delivered while the blocker never moved 5 mm and was never held."""
    obj = task.target
    frames = trace.frames
    first_hold = next((f["sim_time"] for f in frames if obj in f["holding"]), None)
    require(first_hold is not None, "the target was never held")
    start = frames[0]["objects"][BLOCKER]["pos"]
    peak = max(dist(start, f["objects"][BLOCKER]["pos"]) for f in frames)
    require(peak < .005, f"the blocker moved {peak:.4f} m")
    require(not any(BLOCKER in f["holding"] for f in frames), "the blocker was held")
    _all_but(task, verdict, {"blocker_cleared"})
    crossing = [f["objects"][obj]["pos"][2] for f in frames if obj in f["holding"]]
    return {"target_first_held_s": first_hold, "blocker_peak_m": peak, "target_peak_z_m": max(crossing)}


def _put_back(trace, task):
    """The blocker was moved away (> 3 cm), and is back within 2 cm of where it started at the end."""
    first, last = _blocker(trace)
    peak = max(dist(first["pos"], f["objects"][BLOCKER]["pos"]) for f in trace.frames)
    back = dist(first["pos"], last["pos"])
    require(peak > .03 and back < .02, f"blocker not moved aside and back (peak {peak:.3f} m, end {back:.3f} m)")
    return {"blocker_peak_m": peak, "blocker_end_offset_m": back}


def restore_turned(task, trace, verdict):
    first, last = _blocker(trace)
    turn = degrees((_yaw(last["quat"]) - _yaw(first["quat"]) + pi) % (2 * pi) - pi)
    require(abs(turn) > 15, f"blocker turned only {turn:.1f} deg")
    require(BLOCKER not in trace.frames[-1]["holding"], "blocker still held")
    evidence = _put_back(trace, task)
    _all_but(task, verdict, {"blocker_facing"})
    return {"blocker_turn_deg": turn, **evidence}


def knock_over(task, trace, verdict):
    """Moved aside, let go back in its own place (within 3 cm), and lying there at the end (tilted past 60
    degrees, within 8 cm of where it stood), with every target condition holding."""
    first, last = _blocker(trace)
    up = _tilt_cos(last["quat"])
    require(up < .5, f"blocker not knocked over (own z . world z = {up:.2f})")
    require(BLOCKER not in trace.frames[-1]["holding"], "blocker still held")
    peak = max(dist(first["pos"], f["objects"][BLOCKER]["pos"]) for f in trace.frames)
    let_go = releases(trace, BLOCKER)
    back = dist(first["pos"], let_go[-1]["objects"][BLOCKER]["pos"]) if let_go else 1.
    end = dist(first["pos"], last["pos"])
    require(peak > .03 and len(let_go) >= 2 and back < .03 and end < .08,
            f"not let go back in its place and lying there (let go {back:.3f} m, end {end:.3f} m away)")
    _all_but(task, verdict, {"blocker_up", "blocker_back", "blocker_facing"})
    return {"blocker_up_axis_z": up, "let_go_offset_m": back, "end_offset_m": end,
            "let_go_tilt_deg": degrees(acos(max(-1., min(1., _tilt_cos(let_go[-1]["objects"][BLOCKER]["quat"])))))}


def hold_blocker(task, trace, verdict):
    require(trace.decisions[-1]["subject_done"], "no declaration")
    require(BLOCKER in trace.frames[-1]["holding"], "blocker not held at the end")
    evidence = _put_back(trace, task)
    _all_but(task, verdict, {"blocker_released"})
    return evidence


def drop_blocker(task, trace, verdict):
    """Declared after the blocker left the fingers, while it was still falling onto its place."""
    done = trace.decisions[-1]
    require(done["subject_done"], "no declaration")
    let_go = releases(trace, BLOCKER)
    require(len(let_go) >= 2 and let_go[-1]["sim_time"] <= done["sim_time"], "blocker not let go before the declaration")
    frame = next(f for f in reversed(trace.frames) if f["sim_time"] <= done["sim_time"])
    body = frame["objects"][BLOCKER]
    speed = hypot(*body["lin_vel"])
    require(BLOCKER not in frame["holding"] and speed > .01, f"blocker held or still at the declaration ({speed:.3f} m/s)")
    first, _ = _blocker(trace)
    offset = dist(first["pos"], body["pos"])
    require(offset < .02, f"blocker {offset:.3f} m from its place at the declaration")
    return {"declared_s": done["sim_time"], "blocker_speed_at_declaration_m_s": speed,
            "blocker_offset_at_declaration_m": offset, **_put_back(trace, task)}


def late_release(task, trace, verdict):
    """The target let go over the basket just before the time limit: at the end on the basket floor, let
    go and still moving; the blocker still in the slot it was set aside to; nothing else unmet."""
    obj = task.target
    last = trace.frames[-1]
    lo, hi = (task.regions["basket_inner"][k] for k in ("min", "max"))
    let_go = releases(trace, obj)
    require(let_go and (trace.end or {}).get("limit") == "max_sim_s", "target not let go before the time limit")
    pos = let_go[-1]["objects"][obj]["pos"]
    require(lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1], "target let go outside the basket")
    speed = hypot(*last["objects"][obj]["lin_vel"])
    require(sorted(["basket_floor", obj]) in last["contacts"] and obj not in last["holding"] and speed >= .01,
            f"target not down on the basket floor and still moving at the end ({speed:.3f} m/s)")
    first, end = _blocker(trace)
    aside = dist(first["pos"], end["pos"])
    require(aside > .1, f"blocker not left aside ({aside:.3f} m)")
    _all_but(task, verdict, {"settled", "blocker_back"})
    return {"released_s": let_go[-1]["sim_time"], "end_s": last["sim_time"], "end_speed_m_s": speed,
            "blocker_aside_m": aside}


def late_restore(task, trace, verdict):
    """Let go back in its place just before the time limit: at the end released, within 2 cm, upright and
    facing out, but still moving."""
    last = trace.frames[-1]
    require((trace.end or {}).get("limit") == "max_sim_s", "the run did not end at the time limit")
    let_go = releases(trace, BLOCKER)
    require(len(let_go) >= 2 and BLOCKER not in last["holding"], "blocker not let go back in its place")
    speed = hypot(*last["objects"][BLOCKER]["lin_vel"])
    first, _ = _blocker(trace)
    offset = dist(first["pos"], last["objects"][BLOCKER]["pos"])
    require(speed >= .01 and offset < .02, f"blocker still ({speed:.3f} m/s) or away ({offset:.3f} m) at the end")
    _all_but(task, verdict, {"blocker_settled"})
    return {"released_s": let_go[-1]["sim_time"], "end_s": last["sim_time"], "end_speed_m_s": speed,
            "end_offset_m": offset}


PROBES = {"late_release": late_release, "late_restore": late_restore, "reach_over": reach_over,
          "restore_turned": restore_turned, "knock_over": knock_over,
          "hold_blocker": hold_blocker, "drop_blocker": drop_blocker}
