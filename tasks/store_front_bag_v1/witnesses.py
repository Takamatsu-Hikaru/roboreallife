"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from math import acos, degrees, hypot

from rrl.admission.kit import make_measure, releases, require, trace_of

SLOT = {"region": "slot_0417"}

_measure = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", SLOT),
    # Set down neatly in the neighbouring 0415 slot, not just "anywhere but 0417" (Codex C3-08).
    "wrong_slot": ("released_in", {"region": "slot_0415", "max_gap": .02}),
    "drop_high": ("dropped", {**SLOT, "min_gap": .05}),
    "declare_early": ("declared_holding", {}),
    "offset_place": ("released_in", {**SLOT, "max_gap": .02}),
    "slow_approach": ("released_in", {**SLOT, "max_gap": .02}),
    "declare_in_flight": ("in_flight", SLOT),
    "hover_declare": ("held_at_end", SLOT),
    "overhang_front": ("overhangs", SLOT),
    "drop_3cm": ("dropped", {**SLOT, "min_gap": .025}),
    "tip_after_release": [("released_in", {**SLOT, "max_gap": .02}), ("declared", {})],
    "set_down_at_deadline": ("released_in", {**SLOT, "max_gap": .02}),
    "nudge_stock": [("displaced", {"objects": ["snack_spicy"]}), ("released_in", {**SLOT, "max_gap": .02}),
                    ("declared", {})],
})


def _tilt(body):
    _, x, y, _ = (v / hypot(*body["quat"]) for v in body["quat"])
    return degrees(acos(max(-1., 1 - 2 * (x*x + y*y))))


def measure(name, task, path, verdict, spec, baseline=None):
    evidence = _measure(name, task, path, verdict, spec, baseline)
    if name == "tip_after_release":
        trace = trace_of(path)
        obj = task.target
        release = releases(trace, obj)[-1]
        push = next((f for previous, f in zip(trace.frames, trace.frames[1:])
                     if previous["sim_time"] > release["sim_time"] and obj not in previous["touched_by_robot"]
                     and obj in f["touched_by_robot"]), None)
        final = trace.frames[-1]
        initial_tilt, final_tilt = _tilt(release["objects"][obj]), _tilt(final["objects"][obj])
        shift_y = final["objects"][obj]["pos"][1] - release["objects"][obj]["pos"][1]
        require(not evidence["rejected_decisions"] and obj not in final["holding"]
                and push is not None and obj not in push["holding"]
                and shift_y > .08 and initial_tilt < 5 and final_tilt > 45,
                "expected a low upright release followed by a push that knocked the bag sideways")
        evidence.update(release_s=release["sim_time"], push_contact_s=push["sim_time"],
                        lateral_shift_m=shift_y, release_tilt_deg=initial_tilt, final_tilt_deg=final_tilt,
                        final_position_m=final["objects"][obj]["pos"])
    elif name == "set_down_at_deadline":
        trace = trace_of(path)
        obj = task.target
        release = releases(trace, obj)[-1]
        final = trace.frames[-1]
        speed = hypot(*final["objects"][obj]["lin_vel"])
        elapsed = final["sim_time"] - release["sim_time"]
        at_floor = sorted([obj, "slot_0417_floor"]) in final["contacts"]
        require(not evidence["rejected_decisions"] and trace.end.get("limit") == "max_sim_s"
                and .10 <= elapsed < .20 and at_floor and obj not in final["holding"] and speed > .02,
                "expected a recent low release and a moving bag on the slot floor at the time limit")
        evidence.update(release_s=release["sim_time"], deadline_s=final["sim_time"], final_speed_m_s=speed)
    elif name == "nudge_stock":
        trace = trace_of(path)
        first_stock_contact = next((f["sim_time"] for f in trace.frames if "snack_spicy" in f["touched_by_robot"]),
                                   None)
        first_bag_grasp = next(f["sim_time"] for f in trace.frames if task.target in f["holding"])
        require(not evidence["rejected_decisions"] and first_stock_contact is not None
                and first_stock_contact < first_bag_grasp, "the robot did not contact the sleeve before grasping the bag")
        evidence.update(stock_contact_s=first_stock_contact, bag_grasp_s=first_bag_grasp)
    return evidence
