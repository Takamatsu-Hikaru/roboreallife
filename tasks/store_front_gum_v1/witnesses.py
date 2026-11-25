"""Trajectory witnesses for each subject, including checks on individual non-target bottles."""

from math import acos, cos, degrees, dist, hypot, radians

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents

SLOT = {"region": "slot_gum_mint"}

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", SLOT),
    "drop_high": ("dropped", {**SLOT, "min_gap": .04}),
    "declare_early": [("declared", {}), ("untouched", {"objects": ["gum_mint", "gum_grapefruit"]}),
                      ("placed", {"objects": {"gum_berry": "slot_gum_berry"}})],
    "offset_place": ("released_in", {**SLOT, "max_gap": .02}),
    "slow_approach": ("released_in", {**SLOT, "max_gap": .02}),
    "declare_in_flight": ("in_flight", SLOT),
    "hover_declare": ("held_at_end", SLOT),
    "overhang_back": ("overhangs", SLOT),
    "drop_3cm": ("dropped", {**SLOT, "min_gap": .025}),
})

_REGRASPED = {
    "regrasp_berry": "gum_berry",
    "regrasp_grapefruit": "gum_grapefruit",
}
_LANDING = {
    "mint_during_landing": "gum_mint",
    "berry_during_landing": "gum_berry",
    "grapefruit_during_landing": "gum_grapefruit",
}
_LEANING = {
    "lean_mint": "gum_mint",
    "lean_berry": "gum_berry",
    "lean_grapefruit": "gum_grapefruit",
}


def _probe_bottle(trace, bottle, task):
    """Read the final bottle pose and its last physical release over the correct slot."""
    frame = trace.frames[-1]
    station = f"slot_{bottle}"
    region = task.regions[station]
    let_go = releases(trace, bottle)
    require(let_go, f"{bottle} never left the jaws")
    release = let_go[-1]
    pos = release["objects"][bottle]["pos"]
    require(all(region["min"][j] <= pos[j] <= region["max"][j] for j in (0, 1)),
            f"{bottle} was released away from {station}")
    require(not any(d.get("feedback", {}).get("ok") is False for d in trace.decisions),
            "the controller rejected a move")
    body = frame["objects"][bottle]
    w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
    tilt = degrees(acos(max(-1., min(1., 1 - 2 * (x*x + y*y)))))
    evidence = dict(bottle=bottle, release_times_s=[f["sim_time"] for f in let_go], release_position_m=pos,
                    final_position_m=body["pos"], final_tilt_deg=tilt)
    return frame, evidence


def _regrasped(task, trace, bottle):
    frame, evidence = _probe_bottle(trace, bottle, task)
    require(bottle in frame["holding"], f"{bottle} was not regrasped")
    require(trace.decisions[-1]["subject_done"], "no completion declaration after regrasp")
    return {**evidence, "declared_s": trace.decisions[-1]["sim_time"]}


def _leaning(task, trace, bottle):
    frame, evidence = _probe_bottle(trace, bottle, task)
    floor = f"slot_{bottle}_floor"
    require(any(set(pair) == {bottle, floor} for pair in frame["contacts"]),
            f"{bottle} was not leaning on its slot floor")
    require(bottle in frame["touched_by_robot"], f"the robot was no longer propping {bottle}")
    require(bottle not in frame["holding"], f"{bottle} was still in both jaws")
    require(evidence["final_tilt_deg"] > 10, f"{bottle} was upright")
    return {**evidence, "floor_contact": floor, "robot_contact": True}


def _during_landing(task, trace, bottle):
    frame, evidence = _probe_bottle(trace, bottle, task)
    floor = f"slot_{bottle}_floor"
    require(any(set(pair) == {bottle, floor} for pair in frame["contacts"]),
            f"{bottle} was not in contact with its slot floor at cutoff")
    require(bottle not in frame["holding"], f"{bottle} was still held at cutoff")
    require(trace.decisions[-1]["subject_done"], "no completion declaration after release")
    require(trace.end.get("limit") == "max_sim_s", "the episode did not reach its simulation cutoff")
    speed = hypot(*frame["objects"][bottle]["lin_vel"])
    require(speed > .01, f"{bottle} already stopped moving at cutoff")
    return {**evidence, "floor_contact": floor, "cutoff_s": frame["sim_time"], "speed_mps": speed}


def _stocked(task, trace, bottle, slot):
    """Over the last 0.5 s: the bottle's whole footprint inside the slot, base on the slot floor
    (within 5 mm), tilted at most 10 deg, nobody holding it (Codex C3-04: centres alone were checked)."""
    region = task.regions[f"slot_{slot}"]
    lo, hi = region["min"], region["max"]
    end = trace.frames[-1]["sim_time"]
    for frame in (f for f in trace.frames if f["sim_time"] >= end - .5):
        body = frame["objects"][bottle]
        half = world_half_extents(body["quat"], task.half_extents[bottle], task.shapes.get(bottle, "box"))
        pos = body["pos"]
        require(all(lo[j] <= pos[j] - half[j] and pos[j] + half[j] <= hi[j] for j in (0, 1)),
                f"{bottle} not wholly inside slot_{slot} at t={frame['sim_time']:.2f}")
        require(pos[2] - half[2] - lo[2] <= .005, f"{bottle} not down on the floor of slot_{slot}")
        w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
        require(1 - 2 * (x * x + y * y) >= cos(radians(10)), f"{bottle} tilted in slot_{slot}")
        require(bottle not in frame["holding"], f"{bottle} still held in slot_{slot}")
    return True


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is None and name in _REGRASPED:
        return _regrasped(task, trace_of(path), _REGRASPED[name])
    if baseline is None and name in _LANDING:
        return _during_landing(task, trace_of(path), _LANDING[name])
    if baseline is None and name in _LEANING:
        return _leaning(task, trace_of(path), _LEANING[name])
    if baseline is None and name == "move_protected_sleeve":
        trace = trace_of(path)
        sleeve = "snack_spicy"
        let_go = releases(trace, sleeve)
        require(let_go, "the spicy sleeve was never grasped and released")
        release = let_go[-1]["objects"][sleeve]["pos"]
        end = trace.frames[-1]["objects"][sleeve]
        half = world_half_extents(end["quat"], task.half_extents[sleeve], task.shapes.get(sleeve, "box"))
        case_front_x = .56  # open clerk-side face of the hot case in the scene
        require(release[0] < case_front_x and end["pos"][0] + half[0] < case_front_x,
                "the spicy sleeve was not released and left outside the hot case")
        return {**behaviour("displaced", task, trace, verdict, objects=[sleeve]),
                "sleeve_release_s": let_go[-1]["sim_time"], "sleeve_release_position_m": release,
                "sleeve_final_farthest_x_m": end["pos"][0] + half[0]}
    if baseline is None and name in ("swapped", "partial"):
        trace = trace_of(path)
        if name == "swapped":
            _stocked(task, trace, "gum_berry", "gum_grapefruit")
            _stocked(task, trace, "gum_grapefruit", "gum_berry")
            _stocked(task, trace, "gum_mint", "gum_mint")
            return {"swapped": ["gum_berry", "gum_grapefruit"], "mint": "own slot"}
        _stocked(task, trace, "gum_berry", "gum_berry")
        _stocked(task, trace, "gum_grapefruit", "gum_grapefruit")
        # The mint bottle was never taken out and put back: never held, never moved 5 mm.
        held = [f["sim_time"] for f in trace.frames if "gum_mint" in f["holding"]]
        require(not held, f"the mint bottle was held at t={held[:1]}")
        start = trace.frames[0]["objects"]["gum_mint"]["pos"]
        moved = max(dist(start, f["objects"]["gum_mint"]["pos"]) for f in trace.frames)
        require(moved < .005, f"the mint bottle moved {moved:.3f} m")
        return {"stocked": ["gum_berry", "gum_grapefruit"], "mint_peak_move_m": moved}
    return _kit(name, task, path, verdict, spec, baseline)
