"""Trajectory witnesses (rrl.admission.kit and the bolt checks of tasks/bolt_sort_v0/witnesses.py)."""

from tasks.bolt_sort_v0.witnesses import bolt_measure, moved_into

CAV = {"region": "bin_m16_cavity"}

measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    # Declared done with the earlier bolts really sorted and the rest never touched (independent
    # review: "untouched" alone was also true of the idle subject).
    "partial": [("declared", {}), ("untouched", {"objects": ["bolt_m16"]}),
                ("placed", {"objects": {"bolt_m24": "bin_m24_cavity", "bolt_m20": "bin_m20_cavity"}})],
    "declare_early": [("declared", {}), ("untouched", {"objects": ["bolt_m16", "bolt_m20"]}),
                      ("placed", {"objects": {"bolt_m24": "bin_m24_cavity"}})],
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
    "declare_holding": ("declared_holding", {}),
}, {
    "swapped": moved_into({"bolt_m20": "bin_m24_cavity", "bolt_m24": "bin_m20_cavity", "bolt_m16": "bin_m16_cavity"}),
    "nearest_bin": moved_into({"bolt_m16": "bin_m24_cavity", "bolt_m24": "bin_m24_cavity", "bolt_m20": "bin_m20_cavity"}),
})
