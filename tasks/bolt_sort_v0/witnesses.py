"""Trajectory witnesses: what each subject must physically have done (rrl.admission.kit), plus three
bolt-specific checks the harder bolt tasks reuse through `bolt_measure`."""

from math import dist, hypot

from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of


def _xy_in(pos, box):
    return all(box["min"][j] <= pos[j] <= box["max"][j] for j in (0, 1))


def landed_unsettled(object_name, region, surface, *, limit=None):
    """Witness an actual release over the bin and a moving, unheld bolt on its floor at cutoff."""
    def check(task, trace, verdict):
        released = releases(trace, object_name)
        require(released, f"{object_name} was never released")
        release = released[-1]
        release_pos = release["objects"][object_name]["pos"]
        require(_xy_in(release_pos, task.regions[region]), f"{object_name} released outside {region}")
        last = trace.frames[-1]
        require(object_name not in last["holding"], f"{object_name} still held")
        require(any(set(pair) == {object_name, surface} for pair in last["contacts"]),
                f"{object_name} not touching {surface} at cutoff")
        landed = next(f for f in trace.frames if f["sim_time"] >= release["sim_time"]
                      and any(set(pair) == {object_name, surface} for pair in f["contacts"]))
        body = last["objects"][object_name]
        speed = hypot(*body["lin_vel"])
        require(speed > .01, f"{object_name} stopped moving: {speed:.4f} m/s")
        if limit is not None:
            require(trace.end["reason"] == "budget_exhausted" and trace.end.get("limit") == limit,
                    f"episode did not end at {limit}")
        return {"object": object_name, "release_s": release["sim_time"], "release_position_m": release_pos,
                "floor": surface, "first_floor_contact_s": landed["sim_time"], "end_s": last["sim_time"],
                "end_position_m": body["pos"], "end_speed_m_s": speed, "end_reason": trace.end["reason"],
                "end_limit": trace.end.get("limit")}
    return check


def delivered(task, trace, verdict, region):
    """The target ended inside `region` with the judge's own inside/supported/released true."""
    final = trace.frames[-1]["objects"][task.target]["pos"]
    require(_xy_in(final, task.regions[region]), f"target not in {region} at the end: {final}")
    unmet = [k for k in ("inside", "supported", "released") if not verdict["conditions"][k]["at_end"]]
    require(not unmet, f"target not delivered: {unmet}")
    return {"final_position_m": final}


def displaced_delivered(objects, region):
    """One of `objects` moved past the undisturbed limit, and the target was still delivered."""
    def check(task, trace, verdict):
        evidence = behaviour("displaced", task, trace, verdict, objects=objects)
        evidence.update(delivered(task, trace, verdict, region))
        return evidence
    return check


def tossed(region):
    """Last release with the target's centre outside the bin's footprint, and it landed inside."""
    def check(task, trace, verdict):
        evidence = behaviour("released_outside", task, trace, verdict, region=region)
        evidence.update(delivered(task, trace, verdict, region))
        return evidence
    return check


def moved_into(objects_regions):
    """Each named object ends with its centre over the named region (e.g. bins swapped)."""
    def check(task, trace, verdict):
        last = trace.frames[-1]["objects"]
        for obj, region in objects_regions.items():
            require(_xy_in(last[obj]["pos"], task.regions[region]), f"{obj} not in {region}: {last[obj]['pos']}")
        first = trace.frames[0]["objects"]
        return {"moved_m": {o: dist(first[o]["pos"], last[o]["pos"]) for o in objects_regions}}
    return check


def bolt_measure(behaviours, custom=None):
    """Kit behaviours by name, with task-specific checks for the names in `custom`."""
    kit = make_measure(behaviours)
    custom = custom or {}

    def measure(name, task, path, verdict, spec, baseline=None):
        if baseline is None:
            # Every subject must have done what it claims: an unreachable target rejects the whole
            # action (gripper included), so no witnessed run may contain a rejected decision.
            trace = trace_of(path)
            rejected = [d["index"] for d in trace.decisions if d.get("feedback", {}).get("ok") is False]
            require(not rejected, f"controller rejected decisions {rejected}")
            if name in custom:
                return custom[name](task, trace, verdict)
        return kit(name, task, path, verdict, spec, baseline)
    return measure


CAV = {"region": "bin_cavity"}

measure = bolt_measure({
    "reference": ("complete", {}),
    "noop": ("idle", {}),
    "wrong_item": ("delivered_other", {"object": "bolt_m24"}),
    "wrong_bin": ("released_outside", CAV),
    "not_released": ("held_at_end", CAV),
    "declare_in_flight": ("in_flight", CAV),
    "hover_declare": ("held_at_end", CAV),
}, {
    "late_release": landed_unsettled("bolt_m20", "bin_cavity", "bin_floor", limit="max_sim_s"),
    "sweep_neighbour": displaced_delivered(["bolt_m16", "bolt_m24"], "bin_cavity"),
    "dump_extra": displaced_delivered(["bolt_m24"], "bin_cavity"),
    "toss_from_outside": tossed("bin_cavity"),
})
