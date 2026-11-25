"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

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

measure = make_measure({**BEHAVIOURS, "wrong_item": ("delivered_other", {"object": "parcel_02"})})
