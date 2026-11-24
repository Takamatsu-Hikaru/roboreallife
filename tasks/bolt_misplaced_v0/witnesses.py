"""Trajectory witnesses (rrl.admission.kit and the bolt checks of tasks/bolt_sort_v0/witnesses.py)."""

from tasks.bolt_sort_v0.witnesses import bolt_measure, displaced_delivered, tossed

CAV = {"region": "bin_m20_cavity"}
M16 = ["bolt_m16_a", "bolt_m16_b", "bolt_m16_c"]

measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "wrong_item": ("delivered_other", {"object": "bolt_m16_a", "ignore": ["m16_kept"]}),
    "wrong_bin": ("released_outside", CAV),
    "not_released": ("held_at_end", CAV),
    "declare_early": ("declared_holding", {}),
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
}, {
    "knock_neighbour": displaced_delivered(M16, "bin_m20_cavity"),
    "extra_m16": displaced_delivered(["bolt_m16_a"], "bin_m20_cavity"),
    "toss_from_outside": tossed("bin_m20_cavity"),
})
