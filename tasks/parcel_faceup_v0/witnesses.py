"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import _base, releases, require

from tasks.parcel_induct_v0.witnesses import (BEHAVIOURS, FRAME, parcel_measure, pushed_at_limit, tilt_deg,
                                              touching, xy_in)


def delivered_label_down(task, trace, verdict):
    """Set down low in the frame, label down when let go and at the end (independent review C7: the old
    witness measured position and release height only, not the angle)."""
    obj = task.target
    let_go = releases(trace, obj)
    require(let_go, "the carton was never grasped and released")
    body = let_go[-1]["objects"][obj]
    box = task.regions["induction_frame"]
    gap = _base(task, obj, body) - box["min"][2]
    last = trace.frames[-1]
    end = last["objects"][obj]
    require(xy_in(body["pos"], box) and gap <= .02, f"not set down in the frame (gap {gap:.3f} m)")
    require(tilt_deg(body["quat"]) > 160. and tilt_deg(end["quat"]) > 160.,
            f"label not down: {tilt_deg(body['quat']):.1f} deg at release, {tilt_deg(end['quat']):.1f} at the end")
    require(obj not in last["holding"] and touching(last, obj, "belt_surface"), "carton not let go on the belt")
    return {"release_gap_m": gap, "release_tilt_deg": tilt_deg(body["quat"]), "end_tilt_deg": tilt_deg(end["quat"])}


measure = parcel_measure({**BEHAVIOURS,
                          "wrong_item": ("delivered_other", {"object": "parcel_02"}),
                          "drop_high": ("dropped", {**FRAME, "min_gap": .05})},
                         {"no_flip": delivered_label_down, "unsettled_at_limit": pushed_at_limit()})
