"""Trajectory witnesses (rrl.admission.kit and the bolt checks of tasks/bolt_sort_v0/witnesses.py)."""

from math import dist

from rrl.admission.kit import behaviour, releases, require
from tasks.bolt_sort_v0.witnesses import bolt_measure, delivered, displaced_delivered, landed_unsettled, moved_into

CAV = {"region": "bin_m20_cavity"}
M16 = ["bolt_m16_a", "bolt_m16_b", "bolt_m16_c"]
EXTRA = M16[0]
EXTRA_IN_BIN = moved_into({EXTRA: CAV["region"]})


def extra_delivered(task, trace, verdict):
    """The protected M16 was released in the destination before delivering the M20 there too."""
    evidence = behaviour("released_in", task.overridden({"target": EXTRA}), trace, verdict, **CAV)
    extra_release = releases(trace, EXTRA)[-1]["sim_time"]
    target_releases = releases(trace, task.target)
    require(target_releases and extra_release < target_releases[-1]["sim_time"],
            "the extra M16 was not released before the target")
    evidence.update(EXTRA_IN_BIN(task, trace, verdict))
    evidence.update(delivered(task, trace, verdict, CAV["region"]))
    return dict(evidence, extra_release_s=extra_release, target_release_s=target_releases[-1]["sim_time"])


def held_and_returned(obj, tolerance=.005):
    """`obj` was held by both jaws at some point, ended within `tolerance` of where it started, and the
    target was still delivered."""
    def check(task, trace, verdict):
        held = [f["sim_time"] for f in trace.frames if obj in f["holding"]]
        require(held, f"{obj} was never held")
        start, end = trace.frames[0]["objects"][obj]["pos"], trace.frames[-1]["objects"][obj]["pos"]
        peak = max(f["objects"][obj]["pos"][2] for f in trace.frames) - start[2]
        offset = dist(start, end)
        require(offset < tolerance, f"{obj} ended {offset:.4f} m from its start")
        evidence = dict(held_from_s=held[0], held_to_s=held[-1], peak_lift_m=peak, final_offset_m=offset)
        evidence.update(delivered(task, trace, verdict, "bin_m20_cavity"))
        return evidence
    return check


measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "wrong_item": ("delivered_other", {"object": "bolt_m16_a", "ignore": ["m16_kept", "m16_untouched"]}),
    "wrong_bin": ("released_outside", CAV),
    "not_released": ("held_at_end", CAV),
    "declare_early": ("declared_holding", {}),
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
}, {
    "knock_neighbour": displaced_delivered(M16, "bin_m20_cavity"),
    "extra_m16": extra_delivered,
    "lift_and_return": held_and_returned("bolt_m16_a"),
    "late_release": landed_unsettled("bolt_m20", "bin_m20_cavity", "bin_m20_floor", limit="max_sim_s"),
})
