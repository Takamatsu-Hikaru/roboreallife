"""Score a built-in motionless policy and the declared reference."""

from rrl.trace import read_trace


def reference(ctx):
    for state in ctx.states:
        path, v = ctx.episode(ctx.reference, state)
        yield dict(ok=v["valid"] and v["success"], state=state, trace=ctx.link(path),
                   reason=v["reason"], fault=v["fault_kind"], unmet=[
                       k for k in ctx.task.required if not v["conditions"][k]["at_end"]])


def noop(ctx):
    state = ctx.states[0]
    path, v = ctx.episode(None, state)
    decisions = read_trace(path).decisions
    stationary = bool(decisions) and all(set(d["action"]) == {"duration_s"} and
                                         d.get("feedback", {}).get("ok") for d in decisions)
    return [dict(ok=stationary and v["valid"] and not v["success"], state=state, trace=ctx.link(path),
                 motion_commands=not stationary, decisions=len(decisions), reason=v["reason"])]
