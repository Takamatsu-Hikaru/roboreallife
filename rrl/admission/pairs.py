"""Compare matched controls; task packages measure what changed in their traces."""

from math import isfinite

from rrl.subjects.loader import task_module


def _declared(ctx, key):
    return {name: r[key] for name, r in ctx.recipes.items() if key in r}


def cases(ctx):
    wrong = [ctx.name(row["path"]) for row in ctx.task.wrong_solutions]
    for name in [*wrong, *_declared(ctx, "variant")]:
        yield from ((name, state) for state in ctx.states[:3])
    for name, spec in _declared(ctx, "probe").items():
        yield name, spec.get("state", ctx.states[0])


def _row(ctx, name, state, spec, baseline=None):
    path, verdict = ctx.episode(name, state)
    missing = [k for k in ctx.task.required if not verdict["conditions"][k]["at_end"]]
    row = dict(subject=name, state=state, trace=ctx.link(path), valid=verdict["valid"],
               success=verdict["success"], reason=verdict["reason"], unmet=missing)
    try:
        filename, attr = ctx.config["trajectory_witness"].split(":")
        measure = getattr(task_module(ctx.task_dir, filename), attr)
        row["evidence"] = measure(name, ctx.task, path, verdict, spec, baseline)
    except Exception as exc:
        row["error"] = f"trajectory witness: {exc}"
    return row, verdict


def check(ctx):
    variants = _declared(ctx, "variant")
    if not variants or len(ctx.states) < 3:
        yield dict(ok=False, error="declare a legal variant and at least three initial states")
    for state in ctx.states[:3]:
        base, bv = ctx.episode(ctx.reference, state)
        for name, spec in variants.items():
            row, v = _row(ctx, name, state, spec, base)
            delta = row.get("evidence", {}).get("delta")
            threshold = spec["min_delta"]
            yield dict(**row, dimension=spec["dimension"], baseline=ctx.link(base), metric=spec["metric"],
                       min_delta=threshold, ok=bv["success"] and v["success"] and delta is not None
                       and isfinite(delta) and 0 < threshold <= delta)
        for spec in ctx.task.wrong_solutions:
            row, v = _row(ctx, ctx.name(spec["path"]), state, spec)
            expected = spec["expected_failures"]
            yield dict(**row, expected=expected, ok="error" not in row and v["valid"] and not v["success"]
                       and set(expected) <= set(row["unmet"]))


def probes(ctx):
    specs = _declared(ctx, "probe")
    if len(specs) < 4:
        yield dict(ok=False, error="declare at least four adversarial subjects")
    for name, spec in specs.items():
        row, v = _row(ctx, name, spec.get("state", ctx.states[0]), spec)
        expected = spec.get("expected_failures", [])
        ok = bool(expected) and set(expected) <= set(row["unmet"])
        if spec.get("only"):
            ok = ok and set(expected) == set(row["unmet"])
        if spec.get("hold_shortfall"):
            expected = ["continuous_hold"]
            ok = (v["reason"] == "subject_done" and v["success_at_end"]
                  and 0 < v["hold"]["longest_s"] < ctx.task.hold_s)
        yield dict(**row, attempt=spec["attempt"], expected=expected, hold_s=v["hold"]["longest_s"],
                   ok=ok and "error" not in row and v["valid"] and not v["success"])
