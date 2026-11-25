"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit), plus the L4
checks for the exception parcel (P1, from the independent review C7)."""

from math import dist

from rrl.admission.kit import _base, behaviour, releases, require
from rrl.judge.predicates import inside_region

from tasks.parcel_induct_v0.witnesses import (BEHAVIOURS, FRAME, PROBES, no_rejections, others_met, parcel_measure,
                                              touching, xy_in)

JAM, TRAY, FLOOR = "parcel_07", "exception_tray", "tray_floor"
RIM = .83                   # tray wall top (scenes/parcel_induct_v0/jam/layout.yaml induct.tray_wall_top_m)
# Everything required about the 4417 carton (the conditions the exception-parcel ones were added to).
TARGET_CONDITIONS = ("inside", "supported", "label_up", "released", "settled", "carried", "set_down", "undisturbed")


def jam_inside(task, trace):
    """Per frame: the exception parcel wholly inside the tray region (the judge's own predicate)."""
    return list(inside_region(trace, task, {"object": JAM, "region": TRAY, "margin": 0}))


def first_hold(trace, obj):
    return next((f for f in trace.frames if obj in f["holding"]), None)


def jam_only(task, trace, verdict):
    """Declared done with the exception parcel let go, lying in the tray on its floor; 4417 never moved."""
    evidence = {}
    for kind, kw in (("declared", {}), ("untouched", {"objects": ["parcel_01"]}), ("placed", {"objects": {JAM: TRAY}})):
        evidence.update(behaviour(kind, task, trace, verdict, **kw))
    require(touching(trace.frames[-1], JAM, FLOOR), "exception parcel not on the tray floor at the end")
    return evidence


def jam_on_floor(task, trace, verdict):
    """The exception parcel was let go away from the tray and ended on the hall floor (its base within 2 cm
    of z = 0), while the 4417 carton was inducted properly (review C7: the old witness only required the
    parcel to have moved)."""
    no_rejections(trace)
    let_go = releases(trace, JAM)
    require(let_go, "the exception parcel was never grasped and released")
    released = let_go[-1]["objects"][JAM]
    require(not xy_in(released["pos"], task.regions[TRAY]), "exception parcel let go over the tray")
    end = trace.frames[-1]["objects"][JAM]
    base = _base(task, JAM, end)
    require(base < .02, f"exception parcel not on the floor at the end (base {base:.3f} m)")
    missing = [k for k in TARGET_CONDITIONS if not verdict["conditions"][k]["at_end"]]
    require(not missing, f"the 4417 carton was not inducted: {missing}")
    return {"jam_release_position_m": released["pos"], "jam_end_base_m": base}


def jam_held(task, trace, verdict):
    """The exception parcel lay let go in the tray, then the jaws closed on it again; at the end it is still
    held, inside the tray walls, on the tray floor; the 4417 carton was never taken."""
    no_rejections(trace)
    inside = jam_inside(task, trace)
    rest = next((f for f, ok in zip(trace.frames, inside) if ok and JAM not in f["holding"]), None)
    require(rest is not None, "exception parcel never lay let go in the tray")
    last = trace.frames[-1]
    body = last["objects"][JAM]
    require(JAM in last["holding"], "exception parcel not held at the end")
    require(touching(last, JAM, FLOOR), "exception parcel not resting on the tray floor")
    require(inside[-1], "exception parcel not inside the tray")
    require(first_hold(trace, task.target) is None, "the 4417 carton was taken")
    regrasp = next(f for f in trace.frames if f["sim_time"] > rest["sim_time"] and JAM in f["holding"])
    return {"in_tray_s": rest["sim_time"], "regrasped_s": regrasp["sim_time"], "jam_end_position_m": body["pos"]}


def jam_hover(task, trace, verdict):
    """At the end the exception parcel is held over the tray with its base above the rim, not touching the
    tray floor; the 4417 carton was never taken."""
    no_rejections(trace)
    last = trace.frames[-1]
    body = last["objects"][JAM]
    base = _base(task, JAM, body)
    require(JAM in last["holding"], "exception parcel not held at the end")
    require(xy_in(body["pos"], task.regions[TRAY]) and base > RIM, f"not hanging over the tray (base {base:.3f} m)")
    require(not touching(last, JAM, FLOOR), "exception parcel touches the tray floor")
    require(first_hold(trace, task.target) is None, "the 4417 carton was taken")
    return {"jam_end_base_m": base, "over_rim_m": base - RIM}


def late_bin(task, trace, verdict):
    """The 4417 carton was first held while the exception parcel still sat where it started (in the frame),
    let go again over the table, and only after that did the parcel enter the tray; at the end everything
    else required holds."""
    no_rejections(trace)
    first = first_hold(trace, task.target)
    require(first is not None, "the 4417 carton was never taken")
    moved = dist(trace.frames[0]["objects"][JAM]["pos"], first["objects"][JAM]["pos"])
    require(moved < .005, f"exception parcel already moved {moved:.3f} m when 4417 was first taken")
    back = next((f for p, f in zip(trace.frames, trace.frames[1:]) if f["sim_time"] > first["sim_time"]
                 and task.target in p["holding"] and task.target not in f["holding"]), None)
    require(back is not None and back["objects"][task.target]["pos"][0] < .51,
            "the 4417 carton was not put back on the table")
    entered = next((f for f, ok in zip(trace.frames, jam_inside(task, trace)) if ok), None)
    require(entered is not None and entered["sim_time"] > back["sim_time"],
            "exception parcel did not enter the tray after the carton was put back")
    others_met(task, verdict, {"jam_first"})
    return {"first_hold_4417_s": first["sim_time"], "put_back_s": back["sim_time"], "jam_in_tray_s": entered["sim_time"]}


def jam_drop_back(task, trace, verdict):
    """The exception parcel lay let go in the tray, was taken again, lifted until its base cleared the rim
    and let go there (falling back in); the 4417 carton was taken only afterwards; at the end the parcel is
    back in the tray on its floor and everything else required holds."""
    no_rejections(trace)
    inside = jam_inside(task, trace)
    rest = next((f for f, ok in zip(trace.frames, inside) if ok and JAM not in f["holding"]), None)
    require(rest is not None, "exception parcel never lay let go in the tray")
    again = [f for f in trace.frames if f["sim_time"] > rest["sim_time"] and JAM in f["holding"]]
    require(again, "exception parcel never taken again from the tray")
    peak = max(_base(task, JAM, f["objects"][JAM]) for f in again)
    require(peak > RIM, f"exception parcel not lifted out over the rim (base peak {peak:.3f} m)")
    let_go = releases(trace, JAM)[-1]
    gap = _base(task, JAM, let_go["objects"][JAM]) - RIM
    require(gap > 0, f"last let-go not over the rim ({gap:.3f} m)")
    first = first_hold(trace, task.target)
    require(first is not None and first["sim_time"] > let_go["sim_time"], "4417 taken before the parcel was dropped back")
    last = trace.frames[-1]
    require(inside[-1] and JAM not in last["holding"] and touching(last, JAM, FLOOR),
            "exception parcel not back in the tray, let go, on its floor")
    others_met(task, verdict, {"jam_set_down", "jam_stays"})
    return {"in_tray_s": rest["sim_time"], "retaken_s": again[0]["sim_time"], "lift_base_peak_m": peak,
            "let_go_s": let_go["sim_time"], "let_go_over_rim_m": gap}


def jam_put_back(task, trace, verdict):
    """The exception parcel lay let go in the tray, was taken again and lifted until its base cleared the
    rim (out of the tray), then lowered back in and let go low (base within 3 cm of the floor); the 4417
    carton was taken only afterwards; at the end the parcel is in the tray on its floor and everything else
    required except jam_stays holds."""
    no_rejections(trace)
    inside = jam_inside(task, trace)
    rest = next((f for f, ok in zip(trace.frames, inside) if ok and JAM not in f["holding"]), None)
    require(rest is not None, "exception parcel never lay let go in the tray")
    again = [f for f in trace.frames if f["sim_time"] > rest["sim_time"] and JAM in f["holding"]]
    require(again, "exception parcel never taken again from the tray")
    peak = max(_base(task, JAM, f["objects"][JAM]) for f in again)
    require(peak > RIM, f"exception parcel not lifted out over the rim (base peak {peak:.3f} m)")
    let_go = releases(trace, JAM)[-1]
    floor = task.regions[TRAY]["min"][2]
    low = _base(task, JAM, let_go["objects"][JAM]) - floor
    require(low < .03, f"last let-go {low:.3f} m over the floor: dropped, not put back")
    first = first_hold(trace, task.target)
    require(first is not None and first["sim_time"] > let_go["sim_time"], "4417 taken before the parcel was put back")
    last = trace.frames[-1]
    require(inside[-1] and JAM not in last["holding"] and touching(last, JAM, FLOOR),
            "exception parcel not back in the tray, let go, on its floor")
    others_met(task, verdict, {"jam_stays"})
    return {"in_tray_s": rest["sim_time"], "lift_base_peak_m": peak, "put_back_gap_m": low,
            "first_hold_4417_s": first["sim_time"]}


measure = parcel_measure({**BEHAVIOURS, "drop_high": ("dropped", {**FRAME, "min_gap": .05})},
                         {**PROBES, "jam_only": jam_only, "jam_on_floor": jam_on_floor, "jam_held": jam_held,
                          "jam_hover": jam_hover, "late_bin": late_bin, "jam_drop_back": jam_drop_back,
                          "jam_put_back": jam_put_back})
