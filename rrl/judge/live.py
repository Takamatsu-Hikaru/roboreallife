"""Advance the live judge once for each appended record, without rescoring old frames."""

from decimal import Decimal

from rrl.schema import check
from rrl.trace import Trace
from . import _verdict, judge
from .predicates import PREDICATES


class LiveJudge:
    def __init__(self, task, trace):
        task = task.for_state(trace.header["init_state"])
        self.task, self.trace = task, trace
        self.conditions = {}
        self.streams = {}
        for name, condition in task.conditions.items():
            params = condition.params.copy()
            if params.get("object") == "$target":
                params["object"] = task.target
            self.streams[name] = PREDICATES[condition.kind][0](trace, task, params)
            self.conditions[name] = dict(ever=False, first_time=None, evidence_frame=None, at_end=False)
        self.stage_frames = []
        self.start = self.first = self.confirmed = None
        self.longest = self.cost = Decimal(0)
        self.hold = Decimal(str(task.hold_s))
        self.cost_limit = Decimal(str(task.budget["max_cost_usd"]))
        self.time_limit = self.deadline = None

    def wrong_layout(self):
        expected = self.task.init_states[self.trace.header["init_state"]]
        return expected is not None and self.trace.header.get("init_state_hash", expected) != expected

    def observe(self, row):
        """Return a verdict only at a stopping boundary. Runner checks equality budgets between actions."""
        if self.wrong_layout():
            return self.result()
        t = Decimal(str(row["sim_time"]))
        if row["type"] == "decision":
            if row["usage"] is not None:
                self.cost += Decimal(str(row["usage"]["usd"]))
            if row.get("subject_done"):
                self.deadline = t + self.hold
            if (self.deadline == t or self.cost > self.cost_limit
                    or len(self.trace.decisions) > self.task.budget["max_decisions"]
                    or row["input"]["instruction"] != self.task.instruction):
                return self.result()
            return None

        i = len(self.trace.frames) - 1
        if i == 0:
            check(row["objects"].keys() == self.task.half_extents.keys(), "frame/task object set mismatch")
            self.time_limit = t + Decimal(str(self.task.budget["max_sim_s"]))
        # Each predicate iterator is suspended at its previous yield. Advance it once,
        # after the new frame is appended, so grasp/release and disturbance history survive.
        for name, stream in self.streams.items():
            state = self.conditions[name]
            state["at_end"] = next(stream)
            if state["at_end"] and not state["ever"]:
                state.update(ever=True, first_time=row["sim_time"], evidence_frame=i)
        while len(self.stage_frames) < len(self.task.stages):
            if not self.conditions[self.task.stages[len(self.stage_frames)]]["at_end"]:
                break
            self.stage_frames.append(i)
        if all(self.conditions[n]["at_end"] for n in self.task.required):
            if self.start is None:
                self.start = i
            duration = t - Decimal(str(self.trace.frames[self.start]["sim_time"]))
            self.longest = max(self.longest, duration)
            if self.confirmed is None and duration >= self.hold:
                self.first, self.confirmed = self.start, i
        else:
            self.start = None
        if self.confirmed is not None or t > self.time_limit or (self.deadline is not None and t >= self.deadline):
            return self.result()
        return None

    def result(self):
        """Serialize the evidence gathered online, also for a runner-terminated budget or fault."""
        if self.wrong_layout():
            # No frames or decisions from an unverified layout are admissible.
            return judge(self.task, Trace(self.trace.header, [], [], self.trace.end))
        return _verdict(self.task, self.trace, self.conditions, self.stage_frames, self.first, self.confirmed,
                        self.longest, self.task.hold_s)
