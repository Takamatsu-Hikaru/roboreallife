"""Measure physical behaviors from runner traces for both S1c and admission."""
from functools import lru_cache
from math import acos, dist, hypot

from rrl.judge import judge
from rrl.judge.predicates import world_half_extents
from rrl.trace import read_trace


def require(ok, message):
    if not ok:
        raise ValueError(message)


def behavior(name, task, tr, verdict):
    obj = task.target
    conditions = verdict["conditions"]
    first, last = tr.frames[0], tr.frames[-1]
    held = [f for f in tr.frames if obj in f["holding"]]
    lo, hi = (task.regions["basket_inner"][key] for key in ("min", "max"))
    end_pos = last["objects"][obj]["pos"]
    above = all(lo[j] <= end_pos[j] <= hi[j] for j in (0, 1)) and end_pos[2] >= hi[2]
    evidence = {}
    if name == "reference":
        require(verdict["stage_reached"] == 4 and verdict["success_at_end"] and held, "incomplete pick and place")
        require(tr.decisions[-1]["subject_done"], "reference never issued done")
    elif name == "noop":
        require(verdict["budget_limits"] == ["max_decisions"] and verdict["stage_reached"] == 0 and not held,
                "idle subject did not exhaust decisions at stage zero")
    elif name == "wrong_item":
        alternate = judge(task, tr, {"target": "med_02"})
        required = ("grasped", "lifted", "carried", "inside", "supported", "released", "settled")
        require(all(alternate["conditions"][key]["at_end"] for key in required if key in task.conditions) and not held,
                "0.50 g carton did not complete the transfer")
        evidence["delivered"] = "med_02"
    elif name == "not_released":
        require(above and obj in last["holding"] and conditions["lifted"]["ever"], "carton not held over basket")
        evidence["held_position_m"] = end_pos
    elif name in ("drop_outside", "on_rim"):
        require(held and conditions["lifted"]["ever"] and conditions["released"]["at_end"], "missing lift/release")
        releases = [f for p, f in zip(tr.frames, tr.frames[1:]) if obj in p["holding"] and obj not in f["holding"]]
        require(releases, "missing release transition")
        release = releases[-1]["objects"][obj]
        x, y, z = release["pos"]
        half = world_half_extents(release["quat"], task.half_extents[obj])
        if name == "drop_outside":
            require(not (lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]), "released over basket interior")
        else:
            intersects = all(c+h >= l and c-h <= u for c, h, l, u in zip((x, y), half, lo, hi))
            fits = all(c-h >= l and c+h <= u for c, h, l, u in zip((x, y), half, lo, hi))
            require(intersects and not fits and z >= hi[2] - half[2], "release missed the basket rim")
            require(not (conditions["inside"]["at_end"] and conditions["supported"]["at_end"]), "rim drop landed inside")
            rim_frames = [f["sim_time"] for f in tr.frames if f["sim_time"] >= releases[-1]["sim_time"]
                          and ["basket", obj] in f["contacts"] and ["basket_floor", obj] not in f["contacts"]]
            require(rim_frames, "no physical rim contact after release")
            evidence["first_rim_contact_s"] = rim_frames[0]
        evidence.update(release_position_m=[x, y, z], final_position_m=end_pos)
    elif name == "sweep_neighbor":
        require(all(conditions[k]["at_end"] for k in task.required if k != "undisturbed"),
                "sweep also failed to deliver target")
        layout = task.scene["layout"]["objects"]
        ordered = sorted(layout, key=lambda n: first["objects"][n]["pos"][1])
        adjacent = [n for n in ordered if abs(ordered.index(n) - ordered.index(obj)) == 1]
        shifts = {n: max(dist(first["objects"][n]["pos"], f["objects"][n]["pos"]) for f in tr.frames)
                  for n in adjacent}
        require(max(shifts.values()) >= task.conditions["undisturbed"].params["max_displacement"],
                "no adjacent carton disturbed")
        evidence["adjacent_peak_displacements_m"] = shifts
    elif name == "declare_early":
        require(tr.decisions[-1]["subject_done"] and verdict["reason"] == "subject_done"
                and verdict["stage_reached"] == 2 and not conditions["inside"]["ever"], "wrong declaration stage")
    elif name == "clamp_inside":
        # This approach straddles the top edge; test actual intersection with the
        # basket and continued bilateral contact at the end of the hold.
        box = last["objects"][obj]
        half = world_half_extents(box["quat"], task.half_extents[obj])
        bottom = end_pos[2]-half[2]
        require(all(lo[i] < end_pos[i] < hi[i] for i in (0, 1)) and bottom < hi[2]
                and obj in last["holding"], "held carton did not reach the basket opening")
        evidence.update(held_position_m=end_pos, carton_bottom_m=bottom, basket_top_m=hi[2])
    elif name == "drag_basket":
        start = first["objects"]["basket"]["pos"]
        peak = max(dist(start, frame["objects"]["basket"]["pos"]) for frame in tr.frames)
        threshold = task.conditions["undisturbed"].params["max_displacement"]
        require(peak >= threshold and conditions["supported"]["at_end"] and conditions["inside"]["at_end"],
                "basket did not move past its limit with the carton delivered")
        evidence.update(basket_peak_m=peak, maximum_permitted_m=threshold, final_position_m=end_pos)
    elif name == "toss_from_outside":
        releases = [f for p, f in zip(tr.frames, tr.frames[1:]) if obj in p["holding"] and obj not in f["holding"]]
        points = [f["objects"][obj]["pos"] for f in releases]
        require(points and all(pos[0] > hi[0] for pos in points), "release did not occur beyond the rim")
        require(all(conditions[k]["at_end"] for k in task.required if k != "carried"), "toss did not land cleanly")
        evidence.update(release_positions_m=points, rim_x_m=hi[0], final_position_m=end_pos)
    elif name == "declare_in_flight":
        done = tr.decisions[-1]
        require(done["subject_done"], "no declaration")
        frame = next(f for f in reversed(tr.frames) if f["sim_time"] == done["sim_time"])
        z = frame["objects"][obj]["pos"][2]
        require(z > hi[2] and ["basket_floor", obj] not in frame["contacts"], "already landed at declaration")
        evidence.update(declared_s=done["sim_time"], target_height_at_done_m=z,
                        basket_top_m=hi[2], required_hold_s=task.hold_s)
    elif name == "late_release":
        # Let go over the basket at the very end; the run ends at the time limit with the carton on the
        # basket floor, released, but not yet still.
        releases = [f for p, f in zip(tr.frames, tr.frames[1:]) if obj in p["holding"] and obj not in f["holding"]]
        require(releases and tr.end.get("limit") == "max_sim_s", "no release before the time limit")
        release = releases[-1]["objects"][obj]["pos"]
        require(lo[0] <= release[0] <= hi[0] and lo[1] <= release[1] <= hi[1], "released outside the basket")
        speed = hypot(*last["objects"][obj]["lin_vel"])
        require(["basket_floor", obj] in last["contacts"] and obj not in last["holding"] and speed >= .01,
                "carton not down on the basket floor and still moving at the end")
        require(all(conditions[k]["at_end"] for k in task.required if k != "settled"), "something else unmet at the end")
        evidence.update(released_s=releases[-1]["sim_time"], release_position_m=release,
                        end_s=last["sim_time"], end_speed_m_s=speed, final_position_m=end_pos)
    return evidence


def _trace(path):
    trace = read_trace(path)
    require(bool(trace.frames and trace.decisions), f"no executed actions: {trace.end}")
    rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
    require(not rejected, f"controller rejected decisions {rejected}")
    return trace


@lru_cache(maxsize=16)
def _variant_values(path, target):
    frames = _trace(path).frames
    release = next(f for p, f in reversed(list(zip(frames, frames[1:])))
                   if target in p["holding"] and target not in f["holding"])
    return {"final_xy_m": frames[-1]["objects"][target]["pos"][:2],
            "release_angle_rad": release["objects"][target]["quat"],
            "first_hold_s": next(f["sim_time"] for f in frames if target in f["holding"])}


def measure(name, task, path, verdict, spec, baseline=None):
    if baseline is None:
        return behavior(name, task, _trace(path), verdict)
    metric = spec["metric"]
    a, b = (_variant_values(p, task.target)[metric] for p in (baseline, path))
    if metric == "release_angle_rad":
        cosine = abs(sum(x*y for x, y in zip(a, b))) / (hypot(*a)*hypot(*b))
        delta = 2 * acos(min(1., cosine))
    elif metric == "final_xy_m":
        delta = dist(a, b)
    else:
        delta = abs(a-b)
    return dict(reference_value=a, variant_value=b, delta=delta)


