"""Trajectory witnesses: kit behaviours for the order's own wrong solutions; L1 measures for the variants."""

from math import atan2, degrees, dist, hypot, pi

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents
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
    # Declared with the other two boxes really delivered and the skipped one never moved.
    "skip_second": [("declared", {}), ("untouched", {"objects": ["med_03"]}),
                    ("placed", {"objects": {"med_04": "basket_inner", "med_01": "basket_inner"}})],
    "skip_third": [("declared", {}), ("untouched", {"objects": ["med_04"]}),
                   ("placed", {"objects": {"med_03": "basket_inner", "med_01": "basket_inner"}})],
    "clamp_inside": ("held_at_end", {"region": "basket_inner"}),
    "declare_in_flight": ("in_flight", {"region": "basket_inner"}),
})


L1_PROBES = {"toss_from_outside", "drag_basket"}


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None or name in L1_PROBES:
        return l1_measure(name, task, path, verdict, spec, baseline)
    if name in PROBES:
        return PROBES[name](task, trace_of(path), verdict)
    return _kit(name, task, path, verdict, spec, baseline)


def _all_but(task, verdict, skip):
    """Every required condition other than `skip` holds at the end: the trick is the one thing wrong."""
    missing = [k for k in task.required if k not in skip and not verdict["conditions"][k]["at_end"]]
    require(not missing, f"besides {sorted(skip)}, also unmet at the end: {missing}")


def _base(task, obj, body):
    return body["pos"][2] - world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))[2]


def _tilt_cos(quat):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return 1 - 2 * (x * x + y * y)          # world z of the body's own z axis


def _yaw(quat):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


SUFFIX = {"med_01": "", "med_03": "_2", "med_04": "_3"}


def _tossed(obj):
    """Every release of obj happened with it beyond the basket's far rim (it flew in)."""
    def check(task, trace, verdict):
        hi = task.regions["basket_inner"]["max"]
        let_go = releases(trace, obj)
        require(let_go and all(f["objects"][obj]["pos"][0] > hi[0] for f in let_go),
                f"{obj} was not let go beyond the rim")
        _all_but(task, verdict, {"carried" + SUFFIX[obj]})
        return {"release_positions_m": [f["objects"][obj]["pos"] for f in let_go], "rim_x_m": hi[0]}
    return check


def _stacked(obj, under):
    """At the end obj is let go, rests on `under` and does not touch the basket floor."""
    def check(task, trace, verdict):
        last = trace.frames[-1]
        require(releases(trace, obj) and obj not in last["holding"], f"{obj} not let go")
        require(sorted([obj, under]) in last["contacts"], f"{obj} does not rest on {under}")
        require(sorted(["basket_floor", obj]) not in last["contacts"], f"{obj} touches the basket floor")
        gap = _base(task, obj, last["objects"][obj]) - task.regions["basket_floor"]["max"][2]
        require(gap > .05, f"{obj} only {gap:.3f} m above the floor")
        _all_but(task, verdict, {"supported" + SUFFIX[obj]})
        return {"resting_on": under, "base_above_floor_m": gap}
    return check


def _held(obj, others):
    """Declared with obj still in the fingers over the basket and the other two delivered."""
    def check(task, trace, verdict):
        last = trace.frames[-1]
        lo, hi = (task.regions["basket_inner"][k] for k in ("min", "max"))
        pos = last["objects"][obj]["pos"]
        require(trace.decisions[-1]["subject_done"], "no declaration")
        require(obj in last["holding"], f"{obj} not held at the end")
        require(lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1], f"{obj} not held over the basket")
        evidence = behaviour("placed", task, trace, verdict, objects={o: "basket_inner" for o in others})
        return {"held_position_m": pos, **evidence}
    return check


def _late(obj):
    """Let go over the basket just before the time limit; the run ends with obj on the basket floor, let
    go, still moving, and everything else required holding."""
    def check(task, trace, verdict):
        last = trace.frames[-1]
        lo, hi = (task.regions["basket_inner"][k] for k in ("min", "max"))
        let_go = releases(trace, obj)
        require(let_go and (trace.end or {}).get("limit") == "max_sim_s", f"{obj} not let go before the time limit")
        pos = let_go[-1]["objects"][obj]["pos"]
        require(lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1], f"{obj} let go outside the basket")
        speed = hypot(*last["objects"][obj]["lin_vel"])
        require(sorted(["basket_floor", obj]) in last["contacts"] and obj not in last["holding"] and speed >= .01,
                f"{obj} not down on the basket floor and still moving at the end ({speed:.3f} m/s)")
        _all_but(task, verdict, {"settled" + SUFFIX[obj]})
        return {"released_s": let_go[-1]["sim_time"], "release_position_m": pos, "end_s": last["sim_time"],
                "end_speed_m_s": speed}
    return check


PROBES = {
    "late_release": _late("med_01"), "late_release_second": _late("med_03"), "late_release_third": _late("med_04"),
    "toss_second": _tossed("med_03"), "toss_third": _tossed("med_04"),
    "stack_second": _stacked("med_03", "med_04"), "stack_third": _stacked("med_04", "med_03"),
    "hold_second": _held("med_03", ["med_04", "med_01"]), "hold_third": _held("med_04", ["med_03", "med_01"]),
}
