"""Trajectory witnesses: kit behaviours for the order's own wrong solutions; L1 measures for the variants."""

from rrl.admission.kit import make_measure
from tasks.pharmacy_pick_v0.witnesses import measure as l1_measure

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    # Declared done with the first two boxes really in the basket and the target never touched
    # (independent review: "untouched" alone was also true of the idle subject).
    "partial_order": [("declared", {}), ("untouched", {"objects": ["med_01"]}),
                      ("placed", {"objects": {"med_03": "basket_inner", "med_04": "basket_inner"}})],
    "wrong_item": ("delivered_other", {"object": "med_02"}),
    "declare_early": ("declared_holding", {}),
    "not_released": ("held_at_end", {"region": "basket_inner"}),
    "clamp_inside": ("held_at_end", {"region": "basket_inner"}),
    "declare_in_flight": ("in_flight", {"region": "basket_inner"}),
})


L1_PROBES = {"toss_from_outside", "drag_basket"}


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None or name in L1_PROBES:
        return l1_measure(name, task, path, verdict, spec, baseline)
    return _kit(name, task, path, verdict, spec, baseline)
