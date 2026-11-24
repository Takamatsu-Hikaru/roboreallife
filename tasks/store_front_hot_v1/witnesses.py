"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit)."""

from rrl.admission.kit import make_measure

TRAY = {"region": "snack_tray"}

measure = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "wrong_flavour": ("delivered_other", {"object": "snack_plain_a"}),
    "not_released": ("held_at_end", TRAY),
    "drop_high": ("dropped", {**TRAY, "min_gap": .04}),
    "declare_early": ("declared_holding", {}),
    "offset_place": ("released_in", {**TRAY, "max_gap": .02}),
    "slow_approach": ("released_in", {**TRAY, "max_gap": .02}),
    "declare_in_flight": ("in_flight", TRAY),
    "hover_declare": ("held_at_end", TRAY),
    "on_the_rim": ("overhangs", TRAY),
    "drop_3cm": ("dropped", {**TRAY, "min_gap": .025}),
})
