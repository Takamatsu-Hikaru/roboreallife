"""Episode accounting and aggregation by track, subject and initial state."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from itertools import combinations
from math import comb
from pathlib import Path
from statistics import mean, median

from rrl.trace import Trace
from .comparison import compare_reports, paired
from .statistics import wilson
from .usage import spend


@dataclass(frozen=True)
class Episode:
    episode_id: str
    trace_path: str
    subject: str
    subject_type: str
    control_mode: str
    init_state: str
    repeat_index: int | None
    valid: bool
    success: bool
    reason: str
    fault_kind: str | None
    action_s: float | None
    sim_elapsed_s: float
    inference_s: float
    known_cost_usd: float
    cost_usd: float | None
    attempt: int = 1
    init_state_hash: str | None = None
    success_once: bool = False
    success_at_end: bool = False
    success_time: float | None = None
    stage_reached: int | None = None
    budget_limits: list[str] = field(default_factory=list)


def episode(trace: Trace, verdict: dict, path: str | Path) -> Episode:
    h = trace.header
    first = trace.frames[0]["sim_time"] if trace.frames else 0.0
    elapsed = trace.frames[-1]["sim_time"] - first if trace.frames else 0.0
    action = None
    if verdict["success"]:
        start = verdict["hold"]["start_frame"]
        action = trace.frames[start]["sim_time"] - first
    inference = sum(d["wall_end"] - d["wall_start"] for d in trace.decisions)
    return Episode(h["episode_id"], str(path), h["subject"]["name"], h["subject"]["type"],
                   h["control_mode"], h["init_state"], h.get("repeat_index"), verdict["valid"],
                   verdict["success"], verdict["reason"], verdict["fault_kind"], action,
                   elapsed, inference, *spend(trace.decisions), attempt=h.get("attempt", 1),
                   init_state_hash=h.get("init_state_hash"), success_once=verdict["success_once"],
                   success_at_end=verdict["success_at_end"], success_time=verdict["success_time"],
                   stage_reached=verdict["stage_reached"], budget_limits=verdict["budget_limits"])


def ids(rows: list[Episode]) -> list[str]:
    return [e.episode_id for e in rows]


def select_attempts(rows: list[Episode]) -> tuple[list[Episode], list[dict]]:
    trials = defaultdict(list)
    for e in rows:
        # S0 files without repeat indices describe individual attempts of unknown pairing.
        identity = e.episode_id if e.repeat_index is None else e.repeat_index
        trials[e.init_state, identity].append(e)
    selected, retries = [], []
    for runs in trials.values():
        runs.sort(key=lambda e: e.attempt)
        if len({e.attempt for e in runs}) != len(runs):
            raise ValueError(f"duplicate attempt for repeat_index {runs[0].repeat_index}: {ids(runs)}")
        last = next((e for e in reversed(runs) if e.valid), runs[-1])
        selected.append(last)
        if runs[-1].attempt > 1:
            retry = {"init_state": last.init_state, "repeat_index": last.repeat_index,
                     "attempt_ids": ids(runs), "selected_id": last.episode_id if last.valid else None}
            if runs[-1].attempt > len(runs):
                retry["missing_attempt_count"] = runs[-1].attempt - len(runs)
            retries.append(retry)
    return sorted(selected, key=lambda e: e.episode_id), retries


def repetitions(states: dict[str, list[Episode]], k: int) -> dict:
    included, excluded = {}, {}
    for state, runs in sorted(states.items()):
        n, c = len(runs), sum(e.success for e in runs)
        row = {"n": n, "c": c, "episode_ids": ids(runs), "estimate": None}
        if k == 1:
            row["ci95"] = wilson(c, n)
        if n >= k:
            row["estimate"] = comb(c, k) / comb(n, k)
            included[state] = row
        else:
            excluded[state] = row
    return {"k": k, "rate": mean(s["estimate"] for s in included.values()) if included else None,
            "states": included, "excluded": excluded}


def summarize(rows: list[Episode], k: int, init_states) -> dict:
    selected, retries = select_attempts(rows)
    valid = [e for e in selected if e.valid]
    successes = [e for e in valid if e.success]
    missing = [e for e in valid if e.cost_usd is None]
    action = {e.episode_id: e.action_s for e in successes}
    cost = sum(Decimal(str(e.known_cost_usd)) for e in valid)
    states = {s: [] for s in init_states}
    for e in selected:
        runs = states.setdefault(e.init_state, [])
        if e.valid:
            runs.append(e)
    limits = dict.fromkeys(("max_sim_s", "max_decisions", "max_cost_usd", "unknown"), 0)
    for e in valid:
        if e.reason == "budget_exhausted":
            for name in e.budget_limits or ["unknown"]:
                limits[name] += 1
    n, c = len(valid), len(successes)
    return {"valid_ids": ids(valid), "success_ids": ids(successes),
            "fault_ids": ids([e for e in rows if not e.valid]), "trial_count": len(selected),
            "unresolved_ids": ids([e for e in selected if not e.valid]),
            "rerun_count": len(rows) - len(selected) + sum(r.get("missing_attempt_count", 0) for r in retries),
            "retries": retries,
            "n": n, "success_rate": c / n if n else None, "ci95": wilson(c, n),
            "pass_1": repetitions(states, 1), "pass_k": repetitions(states, k),
            "stage_counts": dict(Counter(str(e.stage_reached) for e in valid if e.stage_reached is not None)),
            "budget_limit_counts": limits, "action_times_s": action,
            "median_action_s": median(action.values()) if c else None,
            "known_cost_usd": float(cost), "unpriced_ids": ids(missing),
            "cost_per_success_usd": float(cost / c) if c and not missing else None,
            "sim_s_per_success": sum(e.sim_elapsed_s for e in valid) / c if c else None,
            "inference_s_per_success": sum(e.inference_s for e in valid) / c if c else None}


def aggregate(rows: list[Episode], k: int = 3, init_states=()) -> dict:
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    catalog, groups = {}, defaultdict(list)
    for e in sorted(rows, key=lambda row: row.episode_id):
        if e.episode_id in catalog:
            raise ValueError(f"duplicate episode_id {e.episode_id} in {e.trace_path}")
        catalog[e.episode_id] = asdict(e)
        groups[(e.control_mode, e.subject_type, e.subject)].append(e)
    summaries = [{"group": key, **summarize(groups[key], k, init_states)} for key in sorted(groups)]
    return {"episodes": catalog, "groups": summaries,
            "paired": [paired(a, catalog, b, catalog) for a, b in combinations(summaries, 2)]}
