"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

SLOT = {"region": "slot_0417"}

measure = make_measure({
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
})
