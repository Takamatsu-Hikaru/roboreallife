"""Trajectory witnesses (rrl.admission.kit and the bolt checks of tasks/bolt_sort_v0/witnesses.py)."""

from rrl.admission.kit import behaviour
from tasks.bolt_sort_v0.witnesses import bolt_measure, displaced_delivered, landed_unsettled, tossed

CAV = {"region": "bin_m20x60_cavity"}


def rocking_release(task, trace, verdict):
    landed = landed_unsettled("bolt_m20x60", "bin_m20x60_cavity", "bin_m20x60_floor")
    return {**behaviour("declared", task, trace, verdict), **landed(task, trace, verdict)}


measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "wrong_item": ("delivered_other", {"object": "bolt_m20x80"}),
    "wrong_bin": ("released_outside", CAV),
    "not_released": ("held_at_end", CAV),
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
}, {
    "rocking_release": rocking_release,
    "sweep_neighbour": displaced_delivered(["bolt_m20x80", "bolt_m16"], "bin_m20x60_cavity"),
    "dump_extra": displaced_delivered(["bolt_m20x80"], "bin_m20x60_cavity"),
    "toss_from_outside": tossed("bin_m20x60_cavity"),
})
