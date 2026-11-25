"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from math import acos, degrees, hypot

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents

TRAY = {"region": "snack_tray"}

_measure = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "wrong_flavour": ("delivered_other", {"object": "snack_plain_a"}),
    "not_released": ("held_at_end", TRAY),
    "drop_high": ("dropped", {**TRAY, "min_gap": .04}),
    "declare_early": ("declared_holding", {}),
    "offset_place": ("released_in", {**TRAY, "max_gap": .02}),
    "slow_approach": ("released_in", {**TRAY, "max_gap": .02}),
    "declare_in_flight": ("in_flight", TRAY),
    "hover_declare": ("held_at_end", TRAY),
    "on_the_rim": ("overhangs", TRAY),
    "drop_3cm": ("dropped", {**TRAY, "min_gap": .025}),
})


def _tilt(frame, obj):
    quat = frame["objects"][obj]["quat"]
    _, x, y, _ = (component / hypot(*quat) for component in quat)
    return degrees(acos(max(-1., 1. - 2. * (x * x + y * y))))


def measure(name, task, path, verdict, spec, baseline=None):
    if name not in {"lean_in_tray", "unsettled_at_limit"}:
        return _measure(name, task, path, verdict, spec, baseline)

    trace = trace_of(path)
    obj = task.target
    end = trace.frames[-1]
    evidence = behaviour("released_in", task, trace, verdict, **TRAY, max_gap=.02)
    require(not evidence["rejected_decisions"], "controller rejected the probe's actions")
    require(obj not in end["holding"], "the sleeve is still held")
    floor = "snack_tray_floor"
    require(any(set(pair) == {obj, floor} for pair in end["contacts"]), "the sleeve did not land on the tray floor")

    release = releases(trace, obj)[-1]
    if name == "lean_in_tray":
        release_tilt = _tilt(release, obj)
        final_tilt = _tilt(end, obj)
        sleeve = end["objects"][obj]
        extent = world_half_extents(sleeve["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))
        tray = task.regions[TRAY["region"]]
        clearance = min(min(c - h - lo, hi - c - h) for c, h, lo, hi in
                        zip(sleeve["pos"], extent, tray["min"], tray["max"]))
        require(release_tilt <= 10. < final_tilt, "the sleeve was not leaned after an upright release")
        require(obj in end["touched_by_robot"], "the hand is not bracing the leaning sleeve")
        require(clearance >= 0., "the sleeve did not fit inside the tray")
        return dict(evidence, release_tilt_deg=release_tilt, final_tilt_deg=final_tilt, tray_clearance_m=clearance,
                    braced_after_release=True)

    speed = hypot(*end["objects"][obj]["lin_vel"])
    require(.005 < evidence["release_gap_m"] <= .02, "the sleeve was not dropped from just above the floor")
    require(trace.end.get("limit") == "max_sim_s", "the time budget did not end the probe")
    require(speed >= task.conditions["settled"].params["max_speed"], "the sleeve was still at the time limit")
    return dict(evidence, released_s=release["sim_time"], final_s=end["sim_time"], final_speed_m_s=speed,
                tray_floor_contact=True)
