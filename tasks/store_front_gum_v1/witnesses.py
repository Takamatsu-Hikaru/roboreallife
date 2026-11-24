"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit, plus two
checks on the non-target bottles that the kit's target-only behaviours cannot express)."""

from rrl.admission.kit import make_measure, require, trace_of

SLOT = {"region": "slot_gum_mint"}

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", SLOT),
    "drop_high": ("dropped", {**SLOT, "min_gap": .04}),
    "declare_early": ("untouched", {"objects": ["gum_mint", "gum_grapefruit"]}),
    "offset_place": ("released_in", {**SLOT, "max_gap": .02}),
    "slow_approach": ("released_in", {**SLOT, "max_gap": .02}),
    "declare_in_flight": ("in_flight", SLOT),
    "hover_declare": ("held_at_end", SLOT),
    "overhang_back": ("overhangs", SLOT),
    "drop_3cm": ("dropped", {**SLOT, "min_gap": .025}),
})


def _in_slot(task, frame, bottle, slot):
    lo, hi = task.regions[f"slot_{slot}"]["min"], task.regions[f"slot_{slot}"]["max"]
    x, y, _ = frame["objects"][bottle]["pos"]
    return lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is None and name in ("swapped", "partial"):
        last = trace_of(path).frames[-1]
        if name == "swapped":
            require(_in_slot(task, last, "gum_berry", "gum_grapefruit")
                    and _in_slot(task, last, "gum_grapefruit", "gum_berry"), "the two bottles were not swapped")
            require(_in_slot(task, last, "gum_mint", "gum_mint"), "the mint bottle is not in its own slot")
            return {"swapped": ["gum_berry", "gum_grapefruit"]}
        require(_in_slot(task, last, "gum_berry", "gum_berry") and _in_slot(task, last, "gum_grapefruit", "gum_grapefruit"),
                "the first two bottles were not stocked")
        first = trace_of(path).frames[0]["objects"]["gum_mint"]["pos"]
        moved = max(abs(a - b) for a, b in zip(first, last["objects"]["gum_mint"]["pos"]))
        require(moved < .005, f"the mint bottle moved {moved:.3f} m")
        return {"stocked": ["gum_berry", "gum_grapefruit"], "mint_moved_m": moved}
    return _kit(name, task, path, verdict, spec, baseline)
