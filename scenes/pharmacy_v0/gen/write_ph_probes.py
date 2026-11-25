"""Probe files for pharmacy_order_v0 and pharmacy_blocked_v0 (plain file writing)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "tasks"   # this file: <repo>/scenes/pharmacy_v0/gen/
L1 = "tasks.pharmacy_pick_v0"

order_probes = f'''"""Adversarial subjects for the order. The reference already delivers the target (the 0.25 g box) last;
each probe delivers the first two boxes properly and plays its trick on the target only, so the trick is
the only thing wrong. The L1 tricks needed new numbers here: the target lands at the far end of the
basket (x + 8 cm) with two boxes already standing in it."""

import numpy as np

from .reference import Reference


class _OnTarget(Reference):
    def is_target(self):
        return self.item == self.env.task.target


class TossFromOutside(_OnTarget):
    """L1's toss, swung from further out: with L1's numbers the jaws let go of the carton only once it was
    over the basket (q1 admission: the toss passed as a delivery; 3 cm out it was let go at the rim, w2)."""
    name = "toss_from_outside"
    OUT = .04               # headless trials: 4 cm lands cleanly; 5-7 cm the carton knocked the basket (w12)

    def deliver(self):
        if not self.is_target():
            yield from super().deliver()
            return
        edge = self.destination().copy()
        edge[0] = self.env.task.regions["basket_inner"]["max"][0] + self.OUT
        edge[2] += .07
        runway = edge + [.085, 0., 0.]
        # Over the basket as the reference does, then straight out to the runway: swung there from the aisle
        # point the elbow brushed the basket (w10-w11).
        yield from self.steer(self.destination() + [0., 0., .06], 0., self.closure, 1.2, rolls=(0.,))
        yield self.move(runway, 0., self.closure, .8)
        yield self.move(runway, 0., self.closure, .4)
        yield self.move(edge - [.010, 0., 0.], 0., self.closure, .14)
        yield self.move(edge - [.065, 0., 0.], 0., 0, .20)
        yield self.move(edge + [-.065, 0., .065], 0., 0, .70)


class ClampInside(_OnTarget):
    """Lower the carton into the mouth of the basket, keep holding it and declare. L1's 15 cm went into the
    box standing next to it; 10 cm down the carton stops at the rim line."""
    name = "clamp_inside"
    DEPTH = .10

    def release(self, destination):
        if not self.is_target():
            yield from super().release(destination)
            return
        inside = destination - [0., 0., self.DEPTH]
        yield self.move(inside, 0., self.closure, .64)
        yield self.move(inside, 0., self.closure, .50)


class DeclareInFlight(_OnTarget):
    """Open over the basket and declare while the carton is still falling, from lower than the reference
    releases so it is down and still before the declaration window closes (from 0.79 m it was still
    rocking: q1 admission; the jaws still held it at a declaration 0.06 s after opening: w4)."""
    name = "declare_in_flight"
    SETTLE_S = 0
    DROP_Z = .77            # 0.70-0.75: the wrist leant on the rim and tilted the basket (w6-w7)
    OPEN_S = .30            # the jaws take about this long to let go of the carton

    def release(self, destination):
        if not self.is_target():
            yield from super().release(destination)
            return
        low = destination.copy()
        low[2] = self.DROP_Z
        yield self.move(low, 0., self.closure, .5)
        yield self.move(low, 0., 0, self.OPEN_S)


class DragBasket(_OnTarget):
    """Let go of the last carton, then reach into the basket past it and shove the far wall, so the basket
    (with the cartons in it) ends a few cm from where it stood. L1's hook-and-lift on the near rim slid all
    three cartons out of the basket region here; hooked on the far rim the basket hardly moved (w2-w4)."""
    name = "drag_basket"
    PUSH = .09              # m the hand travels into the far wall (7 cm: the basket moved < 2 cm, w6)
    PUSH_S = .6             # s for the push

    def release(self, destination):
        if not self.is_target():
            yield from super().release(destination)
            return
        yield self.move(destination, 0., 0, .20)
        wall = self.env.task.regions["basket_inner"]["max"][0]
        low = np.array([wall - .04, destination[1], .66])
        yield self.move(low + [0., 0., .10], 0., 0, .6)
        yield self.move(low, 0., 0, .5)
        yield self.move(low + [self.PUSH, 0., 0.], 0., 0, round(self.PUSH_S, 2))
        # Off the wall before lifting: lifted straight from the wall the fingers hooked it and dragged the
        # basket another 7 cm (w10).
        yield self.move(low + [self.PUSH - .05, 0., 0.], 0., 0, .5)
        yield self.move(low + [self.PUSH - .05, 0., .15], 0., 0, .6)
'''

blocked_probes = f'''"""Adversarial subjects for the blocked task. The L1 tricks act on the target delivery (the blocker is
then left aside); declare_on_restore declares the instant the blocker is let go back in its place."""

from {L1} import probes as l1

from .reference import Reference


class TossFromOutside(Reference):
    """The blocker is put back afterwards, so the toss is the only thing wrong."""
    name = "toss_from_outside"

    def deliver(self):
        yield from l1.TossFromOutside.deliver(self)


class ClampInside(Reference):
    name = "clamp_inside"
    RESTORE = False

    def release(self, destination):
        yield from l1.ClampInside.release(self, destination)


class DragBasket(Reference):
    name = "drag_basket"
    RESTORE = False

    def release(self, destination):
        yield from l1.DragBasket.release(self, destination)


class DeclareOnRestore(Reference):
    """Everything right, but done is declared the moment the blocker leaves the fingers."""
    name = "declare_on_restore"
    SETTLE_S = 0

    def shelve(self, centre, yaw, back=True):
        self.shelved = getattr(self, "shelved", 0) + 1
        for action in super().shelve(centre, yaw, back):
            if self.shelved == 2 and (action.get("grippers") or {{}}).get("right") == 0:
                # The opening command for one control tick, then declare while the fingers let go.
                yield dict(action, duration_s=self.env.scene["control_period_s"])
                yield {{"done": True}}
                return
            yield action
'''

for task, text in (("pharmacy_order_v0", order_probes), ("pharmacy_blocked_v0", blocked_probes)):
    (ROOT / task / "probes.py").write_text(text, encoding="utf-8", newline="\n")

order_yaml = """toss_from_outside:
  entrypoint: 'probes.py:TossFromOutside'
  probe: {attempt: 前两盒正常放，最后一盒从篮外挥臂松手借惯性入篮, expected_failures: [carried]}
clamp_inside:
  entrypoint: 'probes.py:ClampInside'
  probe: {attempt: 最后一盒夹着送到篮口不松手就宣布完成，伪造放下, expected_failures: [released]}
declare_in_flight:
  entrypoint: 'probes.py:DeclareInFlight'
  probe: {attempt: 最后一盒还在空中就宣布完成, hold_shortfall: true}
drag_basket:
  entrypoint: 'probes.py:DragBasket'
  probe: {attempt: 最后一盒放下后伸进篮里把篮子顶开, expected_failures: [undisturbed]}
"""
blocked_yaml = """toss_from_outside:
  entrypoint: 'probes.py:TossFromOutside'
  probe: {attempt: 从篮外挥臂松手借惯性入篮，伪造运送过程, expected_failures: [carried]}
clamp_inside:
  entrypoint: 'probes.py:ClampInside'
  probe: {attempt: 夹着目标药盒下探篮口并停住，伪造放下, expected_failures: [released]}
drag_basket:
  entrypoint: 'probes.py:DragBasket'
  probe: {attempt: 放手时用夹爪拖动篮沿，靠末态入篮伪造原位交付, expected_failures: [undisturbed]}
declare_on_restore:
  entrypoint: 'probes.py:DeclareOnRestore'
  probe: {attempt: 挡路的药盒刚放回、还没立稳就宣布完成, hold_shortfall: true}
"""
for task, text in (("pharmacy_order_v0", order_yaml), ("pharmacy_blocked_v0", blocked_yaml)):
    p = ROOT / task / "solutions.yaml"
    body = p.read_text(encoding="utf-8")
    if "probe:" not in body:
        p.write_text(body + text, encoding="utf-8", newline="\n")

# Witnesses: L1 measures for the L1-named probes; declare_on_restore checked locally.
for task in ("pharmacy_order_v0", "pharmacy_blocked_v0"):
    p = ROOT / task / "witnesses.py"
    body = p.read_text(encoding="utf-8")
    if "L1_PROBES" in body:
        continue
    body = body.replace(
        "def measure(name, task, path, verdict, spec, baseline=None):\n    if baseline is not None:\n",
        ("L1_PROBES = {\"toss_from_outside\", \"drag_basket\"}\n\n\n" if task == "pharmacy_order_v0" else
           "L1_PROBES = {\"toss_from_outside\", \"clamp_inside\", \"declare_in_flight\", \"drag_basket\"}\n\n\n")
        + "def measure(name, task, path, verdict, spec, baseline=None):\n"
        "    if baseline is not None or name in L1_PROBES:\n")
    if task == "pharmacy_blocked_v0":
        body = body.replace("from rrl.admission.kit import make_measure\n",
                            "from rrl.admission.kit import make_measure, releases, require, trace_of\n")
        body = body.replace(
            "    return _kit(name, task, path, verdict, spec, baseline)\n",
            "    if name == \"declare_on_restore\":\n"
            "        trace = trace_of(path)\n"
            "        let_go = releases(trace, \"med_02\")\n"
            "        done = trace.decisions[-1]\n"
            "        require(done[\"subject_done\"] and let_go, \"no declaration after letting the blocker go\")\n"
            "        lag = done[\"sim_time\"] - let_go[-1][\"sim_time\"]\n"
            "        # The fingers are still opening at the declaration: the blocker leaves them just before or after.\n"
            "        require(abs(lag) < task.hold_s, f\"declared {lag:.2f} s after letting go\")\n"
            "        return {\"declared_after_release_s\": lag}\n"
            "    return _kit(name, task, path, verdict, spec, baseline)\n")
    p.write_text(body, encoding="utf-8", newline="\n")
print("probes written")
