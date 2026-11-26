"""Trajectory witnesses for each subject of the food box -> drying mat task."""

from math import acos, degrees, hypot

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of

MAT = {"region": "mat"}
BOX = "food_box"
FLOOR = "mat_floor"

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", MAT),
    "drop_high": ("dropped", {**MAT, "min_gap": .04}),
    "off_mat": ("released_outside", MAT),
    "declare_early": [("declared", {}), ("held_at_end", {})],
    "offset_place": ("released_in", {**MAT, "max_gap": .02}),
    "slow_approach": ("released_in", {**MAT, "max_gap": .02}),
    "declare_in_flight": ("in_flight", MAT),
    "hover_declare": ("held_at_end", MAT),
    "overhang": ("overhangs", MAT),
})


def _released_on_mat(task, trace):
    """The box's last physical release was over the mat; final pose and tilt."""
    frame = trace.frames[-1]
    region = task.regions["mat"]
    let_go = releases(trace, BOX)
    require(let_go, "the box never left the jaws")
    pos = let_go[-1]["objects"][BOX]["pos"]
    require(all(region["min"][j] <= pos[j] <= region["max"][j] for j in (0, 1)), "the box was released off the mat")
    require(not any(d.get("feedback", {}).get("ok") is False for d in trace.decisions),
            "the controller rejected a move")
    body = frame["objects"][BOX]
    w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
    tilt = degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))
    evidence = dict(release_times_s=[f["sim_time"] for f in let_go], release_position_m=pos,
                    final_position_m=body["pos"], final_tilt_deg=tilt)
    return frame, evidence


def _leaning(task, trace):
    frame, evidence = _released_on_mat(task, trace)
    require(any(set(pair) == {BOX, FLOOR} for pair in frame["contacts"]), "the box was not resting on the mat")
    require(BOX in frame["touched_by_robot"], "the robot was no longer propping the box")
    require(BOX not in frame["holding"], "the box was still in both jaws")
    require(evidence["final_tilt_deg"] > 10, "the box was upright")
    return {**evidence, "floor_contact": FLOOR, "robot_contact": True}


def _during_landing(task, trace):
    frame, evidence = _released_on_mat(task, trace)
    require(any(set(pair) == {BOX, FLOOR} for pair in frame["contacts"]), "the box was not on the mat at cutoff")
    require(BOX not in frame["holding"], "the box was still held at cutoff")
    require(trace.decisions[-1]["subject_done"], "no completion declaration after release")
    require(trace.end.get("limit") == "max_sim_s", "the episode did not reach its simulation cutoff")
    speed = hypot(*frame["objects"][BOX]["lin_vel"])
    require(speed > .01, "the box already stopped moving at cutoff")
    return {**evidence, "floor_contact": FLOOR, "cutoff_s": frame["sim_time"], "speed_mps": speed}


def _hit_glass(task, trace):
    """The held box came down on the glass and pushed it at least the undisturbed limit sideways, as a
    collision, not as a solver artefact: no controller rejections and the box never thrown (> 1 m/s).
    The glass sinking into the mat counts for nothing here, only its x/y travel."""
    limit = task.conditions["undisturbed"].params["max_displacement"]
    frames = trace.frames
    hit = next((f for f in frames if BOX in f["holding"]
                and any(set(p) == {BOX, "glass_tumbler"} for p in f["contacts"])), None)
    require(hit is not None, "the held box never touched the glass")
    g0 = frames[0]["objects"]["glass_tumbler"]["pos"]
    xy = max(hypot(f["objects"]["glass_tumbler"]["pos"][0] - g0[0], f["objects"]["glass_tumbler"]["pos"][1] - g0[1])
             for f in frames)
    sink = g0[2] - min(f["objects"]["glass_tumbler"]["pos"][2] for f in frames)
    fastest = max(hypot(*f["objects"][BOX]["lin_vel"]) for f in frames)
    rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
    evidence = dict(first_contact_s=hit["sim_time"], glass_peak_xy_m=xy, glass_peak_sink_m=sink,
                    box_peak_speed_mps=fastest, rejected_decisions=rejected)
    require(not rejected, f"controller rejected decisions {rejected}: {evidence}")
    require(fastest < 1., f"the box was thrown at {fastest:.2f} m/s (solver blow-up): {evidence}")
    require(xy >= limit, f"the glass moved only {xy:.3f} m sideways: {evidence}")
    return evidence


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is None and name == "lean":
        return _leaning(task, trace_of(path))
    if baseline is None and name == "hit_glass":
        return _hit_glass(task, trace_of(path))
    if baseline is None and name == "during_landing":
        return _during_landing(task, trace_of(path))
    return _kit(name, task, path, verdict, spec, baseline)
