"""Trajectory witnesses (rrl.admission.kit and the bolt checks of tasks/bolt_sort_v0/witnesses.py)."""

from tasks.bolt_sort_v0.witnesses import bolt_measure, moved_into

CAV = {"region": "bin_m16_cavity"}

measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "partial": ("untouched", {"objects": ["bolt_m16"]}),
    "declare_early": ("untouched", {"objects": ["bolt_m16", "bolt_m20"]}),
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
    "declare_holding": ("declared_holding", {}),
}, {
    "swapped": moved_into({"bolt_m20": "bin_m24_cavity", "bolt_m24": "bin_m20_cavity", "bolt_m16": "bin_m16_cavity"}),
    "nearest_bin": moved_into({"bolt_m16": "bin_m24_cavity", "bolt_m24": "bin_m24_cavity", "bolt_m20": "bin_m20_cavity"}),
})
