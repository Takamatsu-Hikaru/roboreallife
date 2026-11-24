"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

INLET = {"region": "conveyor_inlet"}

measure = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", INLET),
    "back_on_amr": ("released_outside", INLET),
    "drop_high": ("dropped", {**INLET, "min_gap": .05}),
    "declare_early": ("declared_holding", {}),
    "offset_place": ("released_in", {**INLET, "max_gap": .02}),
    "slow_approach": ("released_in", {**INLET, "max_gap": .02}),
    "declare_in_flight": ("in_flight", INLET),
    "hover_declare": ("held_at_end", INLET),
    "overhang_inlet": ("overhangs", INLET),
    "drop_3cm": ("dropped", {**INLET, "min_gap": .025}),
})
