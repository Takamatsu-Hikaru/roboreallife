"""Trajectory witnesses: kit behaviours for this task's wrong solutions; L1 measures for the variants."""

from rrl.admission.kit import make_measure, releases, require, trace_of
from tasks.pharmacy_pick_v0.witnesses import measure as l1_measure

_kit = make_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "skip_restore": ("displaced", {"objects": ["med_02"], "limit": .02, "ignore": ["blocker_back"]}),
    "take_blocker": ("delivered_other", {"object": "med_02", "ignore": ["blocker_back"]}),
    "declare_early": ("declared_holding", {}),
    "not_released": ("held_at_end", {"region": "basket_inner"}),
})


L1_PROBES = {"toss_from_outside", "clamp_inside", "declare_in_flight", "drag_basket"}


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None or name in L1_PROBES:
        return l1_measure(name, task, path, verdict, spec, baseline)
    if name == "declare_on_restore":
        trace = trace_of(path)
        let_go = releases(trace, "med_02")
        done = trace.decisions[-1]
        require(done["subject_done"] and let_go, "no declaration after letting the blocker go")
        lag = done["sim_time"] - let_go[-1]["sim_time"]
        # The fingers are still opening at the declaration: the blocker leaves them just before or after.
        require(abs(lag) < task.hold_s, f"declared {lag:.2f} s after letting go")
        return {"declared_after_release_s": lag}
    return _kit(name, task, path, verdict, spec, baseline)
