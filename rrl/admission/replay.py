"""Run in two independent interpreters, with a real predecessor in just one."""

from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from multiprocessing import get_context
import os

from rrl.trace import read_trace
from .episodes import run_case


def _sequence(task_dir, name, states, out, suffix):
    runs = [run_case(task_dir, name, state, out / str(i), suffix) for i, state in enumerate(states)]
    return os.getpid(), runs


def _digests(trace):
    for frame in trace.frames:
        physical = {k: v for k, v in frame.items() if k != "wall_time"}
        yield hashlib.sha256(json.dumps(physical, sort_keys=True, separators=(",", ":")).encode()).digest()


def check(ctx):
    state = ctx.states[0]
    prior = ctx.states[-1]
    with ProcessPoolExecutor(2, mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
        jobs = [pool.submit(_sequence, ctx.task_dir, ctx.task.reference_solution, states, ctx.out / label, ctx.suffix)
                for label, states in (("fresh", [state]), ("history", [prior, state]))]
    views = []
    hashes = []
    results = []
    for job in jobs:
        pid, runs = job.result()
        path, verdict = runs[-1]
        tr = read_trace(path)
        digests = list(_digests(tr))
        hashes.append(digests)
        results.append(verdict)
        views.append(dict(pid=pid, trace=ctx.link(path), prior=[ctx.link(p) for p, _ in runs[:-1]],
                          valid=all(v["valid"] for _, v in runs), frames=len(digests),
                          init_hash=tr.header.get("init_state_hash"), sha256=hashlib.sha256(b"".join(digests)).hexdigest()))
    a, b = hashes
    first_diff = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y),
                      None if len(a) == len(b) else min(len(a), len(b)))
    ok = (bool(a) and first_diff is None and results[0] == results[1] and all(v["valid"] for v in views)
          and views[0]["init_hash"] == views[1]["init_hash"] and views[0]["pid"] != views[1]["pid"])
    return [dict(ok=ok, state=state, first_different_frame=first_diff, verdict_equal=results[0]==results[1],
                 fresh=views[0], after_prior=views[1], excluded=["wall_time"])]
