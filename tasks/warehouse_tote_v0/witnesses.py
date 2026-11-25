"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit, plus the
warehouse kinds in wh_witness.py)."""

from .wh_witness import make_wh_measure

INLET = {"region": "conveyor_inlet"}

measure = make_wh_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "not_released": ("held_at_end", INLET),
    "back_on_amr": ("released_outside", INLET),
    "drop_high": ("dropped", {**INLET, "min_gap": .05}),
    "declare_early": ("declared_holding", {}),
    # Shoved the lower-deck tote past the 2 cm limit, everything else done (kit: displaced).
    "knock_lower": ("displaced", {"objects": ["tote_c"]}),
    # Raised 3 cm by one hand before the second took hold, then delivered and set down.
    "one_hand": [("one_pinch_lift", {}), ("released_in", {**INLET, "max_gap": .02})],
    "offset_place": ("released_in", {**INLET, "max_gap": .02}),
    "slow_approach": ("released_in", {**INLET, "max_gap": .02}),
    "declare_in_flight": ("in_flight", INLET),
    "hover_declare": ("held_at_end", INLET),
    "overhang_inlet": ("overhangs", INLET),
    "drop_3cm": ("dropped", {**INLET, "min_gap": .025}),
})
