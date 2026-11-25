"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit), plus the
parcel-specific checks of the P1 coverage probes (reused by the L2-L4 packages through parcel_measure)."""

from math import acos, degrees, hypot

from rrl.admission.kit import _base, make_measure, releases, require, trace_of

FRAME = {"region": "induction_frame"}

BEHAVIOURS = {
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", FRAME),
    "outside_frame": ("released_outside", FRAME),
    "offset_place": ("released_in", {**FRAME, "max_gap": .02}),
    "slow_approach": ("released_in", {**FRAME, "max_gap": .02}),
    "declare_in_flight": ("in_flight", FRAME),
    "hover_declare": ("held_at_end", FRAME),
    "overhang_side": ("overhangs", FRAME),
    "drop_3cm": ("dropped", {**FRAME, "min_gap": .025}),
}


def tilt_deg(quat):
    """Angle between the body's +Z (the label face) and world +Z."""
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))


def xy_in(pos, box):
    return all(box["min"][j] <= pos[j] <= box["max"][j] for j in (0, 1))


def touching(frame, obj, surface):
    return any(set(pair) == {obj, surface} for pair in frame["contacts"])


def no_rejections(trace):
    rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
    require(not rejected, f"controller rejected decisions {rejected}")


def set_down_release(task, trace, obj, region, max_gap):
    """The object's last raw release: centre over `region`, base at most max_gap over its floor, tilted at
    most 10 degrees (what was_set_down accepts). Returns that frame and the gap."""
    let_go = releases(trace, obj)
    require(let_go, f"{obj} was never grasped and released")
    frame = let_go[-1]
    body = frame["objects"][obj]
    box = task.regions[region]
    gap = _base(task, obj, body) - box["min"][2]
    require(xy_in(body["pos"], box), f"{obj} let go outside {region}")
    require(gap <= max_gap, f"{obj} let go {gap:.3f} m over the {region} floor")
    require(tilt_deg(body["quat"]) <= 10., f"{obj} let go tilted {tilt_deg(body['quat']):.1f} deg")
    return frame, gap


def others_met(task, verdict, skip):
    """Every required condition except `skip` holds at the end."""
    missing = [k for k in task.required if k not in skip and not verdict["conditions"][k]["at_end"]]
    require(not missing, f"besides {sorted(skip)}, also unmet at the end: {missing}")


def tipped_after_set_down(region="induction_frame", surface="belt_surface"):
    """A proper set-down, then the robot touched the carton again and it ended on its side (label tilted
    past 60 degrees), let go, on the belt, centre in the frame."""
    def check(task, trace, verdict):
        obj = task.target
        no_rejections(trace)
        frame, gap = set_down_release(task, trace, obj, region, .02)
        # The robot itself turned it over: touching it while it was already tipping (not just the fingers
        # opening off a level carton).
        touch = next((f for f in trace.frames if f["sim_time"] > frame["sim_time"] and obj in f["touched_by_robot"]
                      and tilt_deg(f["objects"][obj]["quat"]) > 15.), None)
        require(touch is not None, "the robot never pushed the let-go carton over")
        last = trace.frames[-1]
        body = last["objects"][obj]
        end_tilt = tilt_deg(body["quat"])
        require(end_tilt > 60., f"carton not on its side at the end (tilt {end_tilt:.1f} deg)")
        require(obj not in last["holding"] and touching(last, obj, surface) and xy_in(body["pos"], task.regions[region]),
                "carton not lying free on the belt in the frame at the end")
        return {"release_s": frame["sim_time"], "release_gap_m": gap,
                "release_tilt_deg": tilt_deg(frame["objects"][obj]["quat"]), "pushed_tipping_s": touch["sim_time"],
                "end_tilt_deg": end_tilt}
    return check


def pushed_at_limit(region="induction_frame", surface="belt_surface"):
    """A proper set-down; the time budget ran out while the robot was touching the let-go carton, which was
    on the belt in the frame and still moving faster than 1 cm/s."""
    def check(task, trace, verdict):
        obj = task.target
        no_rejections(trace)
        frame, gap = set_down_release(task, trace, obj, region, .02)
        require(trace.end["reason"] == "budget_exhausted" and trace.end.get("limit") == "max_sim_s",
                f"episode did not end at the time limit: {trace.end}")
        last = trace.frames[-1]
        body = last["objects"][obj]
        speed = hypot(*body["lin_vel"])
        require(obj in last["touched_by_robot"], "the robot was not pushing the carton at the cutoff")
        require(speed > .01, f"carton not moving at the cutoff ({speed:.4f} m/s)")
        require(obj not in last["holding"] and touching(last, obj, surface) and xy_in(body["pos"], task.regions[region]),
                "carton not free on the belt in the frame at the cutoff")
        start = next(f for f in trace.frames if f["sim_time"] > frame["sim_time"] and obj in f["touched_by_robot"])
        moved = hypot(*(a - b for a, b in zip(body["pos"][:2], frame["objects"][obj]["pos"][:2])))
        return {"release_s": frame["sim_time"], "release_gap_m": gap, "push_from_s": start["sim_time"],
                "end_s": last["sim_time"], "end_speed_m_s": speed, "moved_since_release_m": moved}
    return check


def parcel_measure(behaviours, custom=None):
    """Kit behaviours by name, with the parcel-specific checks for the names in `custom`."""
    kit = make_measure(behaviours)
    custom = custom or {}

    def measure(name, task, path, verdict, spec, baseline=None):
        if baseline is None and name in custom:
            return custom[name](task, trace_of(path), verdict)
        return kit(name, task, path, verdict, spec, baseline)
    return measure


PROBES = {"tip_over": tipped_after_set_down(), "unsettled_at_limit": pushed_at_limit()}

measure = parcel_measure({**BEHAVIOURS, "wrong_item": ("delivered_other", {"object": "parcel_02"})}, PROBES)
