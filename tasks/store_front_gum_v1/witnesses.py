"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit, plus two
checks on the non-target bottles that the kit's target-only behaviours cannot express)."""

from math import cos, dist, hypot, radians

from rrl.admission.kit import make_measure, require, trace_of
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
