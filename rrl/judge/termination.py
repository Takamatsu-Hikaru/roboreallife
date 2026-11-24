"""Apply episode stopping rules in record order, including decisions after their frame."""

from decimal import Decimal

from rrl.trace import Trace


def _result(reason, frame, priced, limits=(), exceeded=()):
    return dict(reason=reason, stop_frame=frame, cost_complete=priced,
                budget_limits=list(limits), budget_exceeded=list(exceeded))


def stopping_rule(trace: Trace, confirmed: int | None, budget: dict, hold_s: float) -> dict:
    frames, decisions = trace.frames, trace.decisions
    end = trace.end or {}
    origin = Decimal(str(frames[0]["sim_time"])) if frames else Decimal(0)
    sim_limit = origin + Decimal(str(budget["max_sim_s"]))
    cost_limit = Decimal(str(budget["max_cost_usd"]))
    deadline = None
    cost, decision_count, priced = Decimal(0), 0, True
    for i, frame in enumerate(frames):
        t = Decimal(str(frame["sim_time"]))
        # A coarse recording may step over both limits. Use the earlier cutoff.
        if deadline is not None and deadline < t and deadline <= sim_limit:
            return _result("subject_done", i - 1, priced)
        if t > sim_limit:
            return _result("budget_exhausted", i - 1, priced, ["max_sim_s"], ["max_sim_s"])
        if i == confirmed:
            return _result("success", i, priced)
        if deadline == t:
            return _result("subject_done", i, priced)

        while decision_count < len(decisions) and decisions[decision_count]["sim_time"] == frame["sim_time"]:
            decision = decisions[decision_count]
            decision_count += 1
            usage = decision["usage"]
            if usage is None:
                priced = False
            else:
                cost += Decimal(str(usage["usd"]))
            exceeded = []
            if decision_count > budget["max_decisions"]:
                exceeded.append("max_decisions")
            if cost > cost_limit:
                exceeded.append("max_cost_usd")
            if exceeded:
                return _result("budget_exhausted", i, priced, exceeded, exceeded)
            if decision.get("subject_done"):
                deadline = t + Decimal(str(hold_s))
                if deadline == t:
                    return _result("subject_done", i, priced)

    reason = end.get("reason", "running")
    if reason == "subject_done" and deadline is not None:
        # The last decision declared completion but the recorder stopped before its deadline.
        return {**_result("fault", len(frames) - 1, priced), "fault_kind": "infra"}
    if reason == "success":
        reason = "conditions_unmet"  # Rejudging with new criteria may change the verdict.
    limits = []
    if reason == "budget_exhausted":
        if "limit" in end:
            limits = [end["limit"]]
        else:
            if frames and t == sim_limit:
                limits.append("max_sim_s")
            if decision_count == budget["max_decisions"]:
                limits.append("max_decisions")
            if cost == cost_limit and priced:
                limits.append("max_cost_usd")
            if len(limits) != 1:
                limits = ["unknown"]  # A tie at equality cannot identify what ended this run.
    return _result(reason, len(frames) - 1, priced, limits)
