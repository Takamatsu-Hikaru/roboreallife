"""Trajectory witnesses for the tea tray with an intruding coffee tin.

Bindings differ per state ($tea_0 ...), so each check first resolves names for the episode's state and
uses the task as scored for that state (its target is that state's tea_0)."""

from math import acos, degrees, hypot, isfinite

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of
from rrl.judge.predicates import world_half_extents

COFFEE = "coffee_tin"
_variants = make_measure({})          # variant metrics only (baseline comparison)


def _tilt(body):
    w, x, y, z = (v / hypot(*body["quat"]) for v in body["quat"])
    return degrees(acos(max(-1., min(1., 1 - 2 * (x * x + y * y)))))


def _no_rejections(trace):
    rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
    require(not rejected, f"controller rejected decisions {rejected}")


def _no_throw(trace, limit=1.):
    """No object ever moved faster than `limit` (a solver blow-up throws tins at several m/s)."""
    peak = max((hypot(*f["objects"][o]["lin_vel"]), o) for f in trace.frames for o in f["objects"])
    require(peak[0] < limit, f"{peak[1]} reached {peak[0]:.2f} m/s")
    return peak[0]


def _coffee_on_counter(task, trace):
    last = trace.frames[-1]
    require(COFFEE not in last["holding"], "the coffee tin is still held")
    require(any(set(p) == {COFFEE, "counter_floor"} for p in last["contacts"]), "the coffee tin is not on the counter")
    return last["objects"][COFFEE]["pos"]


def _finite(value):
    if isinstance(value, float):
        return isfinite(value)
    if isinstance(value, (list, tuple)):
        return all(map(_finite, value))
    if isinstance(value, dict):
        return all(map(_finite, value.values()))
    return True


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is not None:
        # The kit reads task.target; tea_0 differs per state, so score the variant on this state's tea_0
        # (with the static target a tin that is never held gave first_hold_s = nan, lead rv1).
        state = trace_of(path).header["init_state"]
        evidence = _variants(name, task.for_state(state), path, verdict, spec, baseline)
        require(_finite(evidence), f"non-finite variant metric: {evidence}")
        return {**evidence, "tea_0": task.bindings[state]["tea_0"]}
    trace = trace_of(path)
    state = trace.header["init_state"]
    bind = task.bindings[state]
    st = task.for_state(state)
    tea = [bind[f"tea_{i}"] for i in range(3)]
    slot = [bind[f"slot_{i}"] for i in range(3)]
    ev = {"tea_0": tea[0]}

    if name == "reference":
        ev.update(behaviour("complete", st, trace, verdict))
    elif name == "noop":
        ev.update(behaviour("idle", st, trace, verdict))
    elif name in ("offset_place", "slow_approach"):
        ev.update(behaviour("released_in", st, trace, verdict, region=slot[0], max_gap=.02))
    elif name == "ignore_coffee":
        # The coffee tin was never touched, the tins with free pads went home, the blocked one stayed out.
        ev.update(behaviour("untouched", st, trace, verdict, objects=[COFFEE]))
        ev.update(behaviour("declared", st, trace, verdict))
        start = trace.frames[0]["objects"][COFFEE]["pos"]
        blocked = [t for t, s in zip(tea, slot) if all(task.regions[s]["min"][j] <= start[j] <= task.regions[s]["max"][j]
                                                       for j in (0, 1))]
        require(len(blocked) == 1, f"the coffee tin is not on an out tea's pad: {blocked}")
        placed = {t: s for t, s in zip(tea, slot) if t not in blocked}
        ev.update(behaviour("placed", st, trace, verdict, objects=placed))
        ev.update(behaviour("untouched", st, trace, verdict, objects=blocked))
        _no_rejections(trace)
        ev["blocked"] = blocked[0]
    elif name == "swapped":
        ev.update(behaviour("placed", st, trace, verdict, objects={tea[0]: slot[1], tea[1]: slot[0], tea[2]: slot[2]}))
        ev["coffee_end_m"] = _coffee_on_counter(task, trace)
        _no_rejections(trace)
    elif name == "coffee_held":
        last = trace.frames[-1]
        require(COFFEE in last["holding"], "the coffee tin is not held at the end")
        start = trace.frames[0]["objects"][COFFEE]["pos"]
        require(last["objects"][COFFEE]["pos"][2] > start[2] + .05, "the coffee tin was not lifted off the pad")
        ev.update(behaviour("declared", st, trace, verdict))
        ev.update(behaviour("untouched", st, trace, verdict, objects=tea))
        ev["coffee_held_at_m"] = last["objects"][COFFEE]["pos"]
    elif name == "by_position":
        # tea_0 ends wholly inside a pad region that is not its own, released and upright.
        others = [r for r in task.regions if r.startswith("slot_") and not r.endswith("_floor") and r != slot[0]]
        body = trace.frames[-1]["objects"][tea[0]]
        half = world_half_extents(body["quat"], task.half_extents[tea[0]], task.shapes.get(tea[0], "box"))
        wrong = [r for r in others if all(task.regions[r]["min"][j] <= body["pos"][j] - half[j]
                                          and body["pos"][j] + half[j] <= task.regions[r]["max"][j] for j in (0, 1))]
        require(len(wrong) == 1, f"{tea[0]} is not standing on another tea's pad")
        ev.update(behaviour("placed", st, trace, verdict, objects={tea[0]: wrong[0]}))
        ev["coffee_end_m"] = _coffee_on_counter(task, trace)
        _no_rejections(trace)
    elif name == "not_released":
        ev.update(behaviour("held_at_end", st, trace, verdict, region=slot[0]))
    elif name == "declare_early":
        ev.update(behaviour("declared", st, trace, verdict))
        # tea_0 was never taken. (Not "untouched" at 5 mm: on home_03 the coffee tin, set down on the
        # counter spot next to it, nudged it 7 mm, l4g.)
        require(not any(tea[0] in f["holding"] for f in trace.frames), f"{tea[0]} was picked up")
        start = trace.frames[0]["objects"][tea[0]]["pos"]
        moved = max(hypot(*(a - b for a, b in zip(f["objects"][tea[0]]["pos"], start))) for f in trace.frames)
        require(moved < .02, f"{tea[0]} was moved {moved:.3f} m")
        ev["tea_0_peak_move_m"] = moved
        done = [t for t in tea if any(t in f["holding"] for f in trace.frames)]
        require(len(done) == 1, f"expected exactly one tin moved before declaring, got {done}")
        ev.update(behaviour("placed", st, trace, verdict, objects={done[0]: slot[tea.index(done[0])]}))
        ev["coffee_end_m"] = _coffee_on_counter(task, trace)
    elif name in ("hold_1", "hold_2"):
        i = int(name[-1])
        last = trace.frames[-1]
        require(tea[i] in last["holding"], f"{tea[i]} is not held at the end")
        pos = last["objects"][tea[i]]["pos"]
        region = task.regions[slot[i]]
        require(all(region["min"][j] <= pos[j] <= region["max"][j] for j in (0, 1)), f"{tea[i]} is not held over its pad")
        ev.update(behaviour("declared", st, trace, verdict))
        ev.update(held=tea[i], held_position_m=pos)
    elif name.startswith("lean_"):
        i = int(name[-1])
        last = trace.frames[-1]
        floor = bind[f"floor_{i}"]
        body = last["objects"][tea[i]]
        require(releases(trace, tea[i]), f"{tea[i]} never left the jaws")
        require(any(set(p) == {tea[i], floor} for p in last["contacts"]), f"{tea[i]} is not resting on its pad")
        require(tea[i] in last["touched_by_robot"], f"the robot is no longer propping {tea[i]}")
        require(tea[i] not in last["holding"], f"{tea[i]} is still in both jaws")
        require(_tilt(body) > 10, f"{tea[i]} is upright ({_tilt(body):.1f} deg)")
        _no_rejections(trace)
        ev.update(leaning=tea[i], final_tilt_deg=_tilt(body), final_position_m=body["pos"], peak_speed_mps=_no_throw(trace))
    elif name.startswith("landing_"):
        i = int(name[-1])
        last = trace.frames[-1]
        floor = bind[f"floor_{i}"]
        require(any(set(p) == {tea[i], floor} for p in last["contacts"]), f"{tea[i]} is not on its pad at cutoff")
        require(tea[i] not in last["holding"], f"{tea[i]} is still held at cutoff")
        require(trace.decisions[-1]["subject_done"], "no completion declaration after release")
        require(trace.end.get("limit") == "max_sim_s", "the episode did not reach its simulation cutoff")
        speed = hypot(*last["objects"][tea[i]]["lin_vel"])
        require(speed > .01, f"{tea[i]} already stopped moving at cutoff")
        ev.update(landing=tea[i], cutoff_s=last["sim_time"], speed_mps=speed)
    elif name in ("coffee_knock", "coffee_landing"):
        last = trace.frames[-1]
        body = last["objects"][COFFEE]
        require(COFFEE not in last["holding"], "the coffee tin is still held")
        # Set down upright on the counter first (released, upright), then pushed over.
        let_go = releases(trace, COFFEE)
        require(let_go, "the coffee tin never left the jaws")
        # The first let-go is the set-down on the counter; the closed hand pushing it over briefly touches
        # it with both jaws, which the recorder also counts as a grasp (l4c).
        require(_tilt(let_go[0]["objects"][COFFEE]) < 10, "the coffee tin was let go tilted")
        _no_rejections(trace)
        if name == "coffee_knock":
            require(_tilt(body) > 60, f"the coffee tin is not lying down ({_tilt(body):.1f} deg)")
            require(any(set(p) == {COFFEE, "counter_floor"} for p in last["contacts"]), "the coffee tin is off the counter")
        else:
            require(trace.end.get("limit") == "max_sim_s", "the episode did not reach its simulation cutoff")
            require(hypot(*body["lin_vel"]) > .01, "the coffee tin already stopped moving at cutoff")
        ev.update(coffee_tilt_deg=_tilt(body), coffee_speed_mps=hypot(*body["lin_vel"]), coffee_end_m=body["pos"],
                  peak_speed_mps=_no_throw(trace, 2.))
    elif name == "move_home":
        ev.update(behaviour("displaced", st, trace, verdict, objects=["tea_oolong"]))
        _no_rejections(trace)
        ev["peak_speed_mps"] = _no_throw(trace)
    else:
        raise ValueError(f"no declared behaviour for {name}")
    require(_finite(ev), f"non-finite evidence: {ev}")
    return ev
