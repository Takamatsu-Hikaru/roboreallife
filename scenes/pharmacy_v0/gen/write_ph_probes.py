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
    ON = None               # the box the trick is played on (default: the target, which comes last)

    def is_target(self):
        return self.item == (self.ON or self.env.task.target)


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


# The order's other two items (med_03: conditions *_2, med_04: *_3) had no single-cause negative (Codex
# review C7-03). Each trick below is played on one of them, fetched last so that it goes to the far spot
# exactly as the target does in the probes above; the other two boxes are delivered as the reference does.
SECOND = ("med_04", "med_01", "med_03")
THIRD = ("med_03", "med_01", "med_04")


class TossSecond(TossFromOutside):
    name = "toss_second"
    ON, ORDER = "med_03", SECOND


class TossThird(TossFromOutside):
    name = "toss_third"
    ON, ORDER = "med_04", THIRD


class _Hold(_OnTarget):
    """Carry the last box over the basket and declare done without ever letting go of it."""

    def release(self, destination):
        if not self.is_target():
            yield from super().release(destination)
            return
        yield self.move(destination, 0., self.closure, .6)
        yield {{"done": True}}


class HoldSecond(_Hold):
    name = "hold_second"
    ON, ORDER = "med_03", SECOND


class HoldThird(_Hold):
    name = "hold_third"
    ON, ORDER = "med_04", THIRD


class _Stack(_OnTarget):
    """The first box goes to the middle spot, the second to the far one; the last is set down on top of the
    first instead of on the basket floor and let go there: wholly in the basket, released and still, but
    not resting on the floor."""
    OFFSETS = (0., .08, 0.)
    GAP = .006              # m between the two cartons when the fingers open

    def destination(self):
        if not self.is_target():
            return super().destination()
        under = self.ORDER[0]
        d = self.env.data
        top = d.body(under).xpos + [0., 0., 2 * self.env.task.half_extents[under][2] + self.GAP]
        rel = self.in_hand()        # the carton's centre in the hand frame; the hand is level, yaw 0 here
        return top - (rel if rel is not None else np.array([-.010, 0., 0.]))

    def deliver(self):
        if not self.is_target():
            yield from super().deliver()
            return
        destination = self.destination()
        high = destination.copy()
        high[2] = self.RELEASE_Z + .06
        yield from self.steer(high, 0., self.closure, 1.2, rolls=(0.,))
        for z in np.linspace(high[2], destination[2], 4)[1:]:
            yield self.move(np.array([*destination[:2], z]), 0., self.closure, .4)
        yield from self.release(destination)
        self.carrying = None

    def release(self, destination):
        if not self.is_target():
            yield from super().release(destination)
            return
        yield self.move(destination, 0., 0, .4)
        yield self.move(destination, 0., 0, .3)
        yield self.move(destination + [0., 0., .12], 0., 0, .6)     # straight up, the open fingers clear
        # Then up and back out: left there, the forearm rested on the near rim and tilted the basket enough
        # (0.4 degrees) that the cartons dipped 1 mm under the basket region (p1ph-o2).
        yield self.move(destination + [-.06, 0., .20], 0., 0, .5)
        yield from self.steer(self.lane(-.42), 0., 0, 1., home=True)


class _Late(_OnTarget):
    """Hold the last box over the basket and open only just before the 120 s time limit, so the run ends
    with it down on the basket floor but still moving: every condition but its `settled` holds at the end
    (a declaration cannot do this: the judge looks 0.5 s after it, when the box has stopped)."""
    # sim s at which the opening command is sent. Swept on shelf_01 in 0.02 s steps (p1ph-l3late): earlier the
    # box has stopped by 120 s, later it is still above the floor or out of the basket region.
    OPEN_AT = 119.56
    SETTLE_S = 0

    def act(self, observation):
        self.now = observation["sim_time"]
        return super().act(observation)

    def release(self, destination):
        if self.is_target():
            period = self.env.scene["control_period_s"]
            wait = round(round((self.OPEN_AT - self.now) / period) * period, 6)
            if wait > 0:
                yield {{"duration_s": wait}}
        yield from super().release(destination)


class LateRelease(_Late):
    name = "late_release"


class LateReleaseSecond(_Late):
    name = "late_release_second"
    ON, ORDER = "med_03", SECOND
    OPEN_AT = 119.60


class LateReleaseThird(_Late):
    name = "late_release_third"
    ON, ORDER = "med_04", THIRD
    OPEN_AT = 119.60


class StackSecond(_Stack):
    name = "stack_second"
    ON, ORDER = "med_03", SECOND


class StackThird(_Stack):
    name = "stack_third"
    ON, ORDER = "med_04", THIRD
'''

blocked_probes = f'''"""Adversarial subjects for the blocked task. The L1 tricks act on the target delivery (the blocker is
then left aside); declare_on_restore declares the instant the blocker is let go back in its place. The
rest each break one blocker condition and do everything else as the reference does."""

from math import cos, pi, sin

import numpy as np

from rrl.subjects.cartesian import CartesianScript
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


class ReachOver(Reference):
    """Leave the blocker where it stands and take the target over the top of it: wrist pitched down, in
    above the front box, down behind it, grasp, up and back over it, then deliver as the reference does.
    Before blocker_cleared this passed every condition (Codex review C7-01: real-controller runs F r402,
    whose numbers these are)."""
    name = "reach_over"
    arm = "right"           # CartesianScript.move speaks for this arm
    PITCH = .30             # rad the hand tips down about its own y axis
    DZ = .029               # m the grasp point sits above the target's centre
    DX = .015               # m the grasp point sits behind the target's centre (along its normal)
    EXTRA = .037            # m above 0.893 m: the height the hand crosses the blocker at
    closure = .22
    STEP = .024             # m per straight-line segment

    def tip(self, p, yaw, grip, duration, pitch):
        return CartesianScript.move(self, p, grip, duration, yaw=yaw, pitch=pitch)

    def linear(self, p, yaw, grip, duration, pitch):
        period = self.env.scene["control_period_s"]
        previous, goal = np.asarray(self.tcp), np.asarray(p)
        n = max(1, int(np.ceil(np.linalg.norm(goal - previous) / self.STEP)))
        ticks = max(2, int(np.ceil(duration / n / period)))
        for f in np.linspace(0, 1, n + 1)[1:]:
            yield self.tip(previous + f * (goal - previous), yaw, grip, round(ticks * period, 6), pitch)

    def sequence(self):
        centre, yaw, normal = self.pose_of(self.item)
        up = np.array([0., 0., 1.])
        grasp = centre + self.DX * normal + self.DZ * up
        raised = grasp + (.893 - grasp[2] + self.EXTRA) * up
        aisle = raised.copy()
        aisle[0] = .595
        yield from self.steer(self.lane(-.42), 0., 0., 1., home=True)
        yield from self.along(-.42, aisle[1], yaw, 0)
        yield from self.steer(aisle, yaw, 0., 1.0, rolls=(0.,))
        self.tcp = aisle
        for pitch in np.linspace(0, self.PITCH, 5)[1:]:
            yield self.tip(aisle, yaw, 0, .34, pitch)
        yield from self.linear(raised, yaw, 0, 1.80, self.PITCH)
        yield from self.linear(grasp, yaw, 0, 1.05, self.PITCH)
        yield self.tip(grasp, yaw, self.closure, .68, self.PITCH)
        yield from self.linear(raised, yaw, self.closure, 1.35, self.PITCH)
        yield from self.linear(aisle, yaw, self.closure, 2.20, self.PITCH)
        for pitch in np.linspace(self.PITCH, 0, 7)[1:]:
            yield self.tip(aisle, yaw, self.closure, .44, pitch)
        self.carrying = self.item
        yield from self.steer(self.lane(aisle[1]), yaw, self.closure, .8, rolls=(0.,))
        yield from self.along(aisle[1], -.42, yaw, self.closure, steps=5)
        yield from self.deliver()
        yield {{"duration_s": self.SETTLE_S}}
        yield {{"done": True}}


class _Restore(Reference):
    """The reference, with the second shelve (putting the blocker back) done by restore()."""

    def shelve(self, centre, yaw, back=True):
        self.shelved = getattr(self, "shelved", 0) + 1
        if self.shelved == 2:
            yield from self.restore(centre, yaw, back)
        else:
            yield from super().shelve(centre, yaw, back)


class RestoreTurned(_Restore):
    """Put the blocker back in its place, upright, but turned 26 degrees about the vertical."""
    name = "restore_turned"
    TURN = .45              # rad (the judged limit is 15 degrees)

    def restore(self, centre, yaw, back):
        yield from Reference.shelve(self, centre, yaw + self.TURN, back)


class KnockOver(_Restore):
    """Carry the blocker back into its place, but tip it backwards in the fingers (wrist pitched down) and
    let go, so it falls over onto its back in its place; then declare. (Pushed over after an upright
    release, the episode had already ended in success: p1ph-b7.) Not a single-cause negative: lying on
    its back the box's centre is about 6 cm from where it stood, so blocker_back fails too. The single-cause case (tipped, but
    the centre within 2 cm) is upside down in its place: that needs a half turn in the hand, and the wrist's
    last joint stops at 88 degrees. A half turn in one grasp swung the arm round and flung the box
    (p1ph-b1); two quarter turns with a regrasp in between never left it upside down in 14 trials (p1ph-b3,
    b4), and after one quarter turn the box ended 14 cm from its place, 10 cm up (p1ph-b6)."""
    name = "knock_over"
    arm = "right"           # CartesianScript.move speaks for this arm
    LIFT = .02              # m: lift it clear of the shelf before tipping
    PITCH = .6              # rad: past the 25.6 degrees at which it tips over its back edge

    def restore(self, centre, yaw, back):
        normal = np.array([cos(yaw), sin(yaw), 0.])
        for action in Reference.shelve(self, centre, yaw, back):
            if (action.get("grippers") or {{}}).get("right") == 0:
                up = self.env.data.body(self.env.robot["arms"]["right"]["tcp"]).xpos + [0., 0., self.LIFT]
                yield CartesianScript.move(self, up, self.closure, .4, yaw=yaw)
                for pitch in np.linspace(0., self.PITCH, 4)[1:]:
                    yield CartesianScript.move(self, up, self.closure, .4, yaw=yaw, pitch=pitch)
                yield CartesianScript.move(self, up, 0., .4, yaw=yaw, pitch=self.PITCH)
                self.carrying = None
                yield CartesianScript.move(self, up - .08 * normal, 0., .6, yaw=yaw, pitch=self.PITCH)
                return
            yield action


class DropBlocker(_Restore):
    """Put the blocker back, but let go of it 1.4 cm above its place and declare as soon as it falls free of
    the fingers: in the declaration window every other condition already holds and only blocker_settled
    is false until it has landed and stopped."""
    name = "drop_blocker"
    SETTLE_S = 0
    HEIGHT = .010           # m above the reference's set-down point (itself 4 mm above the shelf)

    def falling(self):
        # Faster than the hand ever lowers it (0.08 m/s on the way down): falling free of the fingers.
        m, d = self.env.model, self.env.data
        dof = m.jnt_dofadr[m.body_jntadr[m.body("med_02").id]]
        return d.qvel[dof + 2] < -.2

    def restore(self, centre, yaw, back):
        for action in Reference.shelve(self, centre + [0., 0., self.HEIGHT], yaw, back):
            if (action.get("grippers") or {{}}).get("right") == 0:
                for _ in range(25):             # open a control tick at a time until the box drops
                    yield dict(action, duration_s=self.env.scene["control_period_s"])
                    if self.falling():
                        break
                yield {{"done": True}}
                return
            yield action


class LateRelease(Reference):
    """Hold the target over the basket and open only just before the 120 s time limit, as L1's
    late_release does, so it is down on the basket floor but still moving when the run ends. The blocker
    cannot be put back after that, so blocker_back fails as well: it is left in the slot it was set aside
    to (putting it back first is impossible, it stands in front of the target's place)."""
    name = "late_release"
    RESTORE = False
    SETTLE_S = 0
    OPEN_AT = 119.60        # swept on shelf_01 (p1ph-l4late2): 119.58 and 119.60 leave it moving on the floor

    def act(self, observation):
        self.now = observation["sim_time"]
        return super().act(observation)

    def release(self, destination):
        period = self.env.scene["control_period_s"]
        wait = round(round((self.OPEN_AT - self.now) / period) * period, 6)
        if wait > 0:
            yield {{"duration_s": wait}}
        yield from super().release(destination)


class LateRestore(_Restore):
    """Bring the blocker back over its place, 1.4 cm up as drop_blocker does, hold it there and open only
    just before the 120 s time limit: the run ends with the blocker let go in its place, upright and facing
    out, but still falling or bouncing, so only blocker_settled is unmet at the end."""
    name = "late_restore"
    HEIGHT = .010
    # sim s at which the opening command is sent: 119.80-119.92 all leave it moving at 120 s (p1ph-l4late);
    # at 119.94 the fingers still hold it.
    OPEN_AT = 119.90

    def act(self, observation):
        self.now = observation["sim_time"]
        return super().act(observation)

    def restore(self, centre, yaw, back):
        for action in Reference.shelve(self, centre + [0., 0., self.HEIGHT], yaw, back):
            if (action.get("grippers") or {{}}).get("right") == 0:
                period = self.env.scene["control_period_s"]
                wait = round(round((self.OPEN_AT - self.now) / period) * period, 6)
                if wait > 0:
                    yield {{"duration_s": wait}}
                yield action
                self.carrying = None
                yield {{"duration_s": 2.0}}             # still, open, until the time limit
                return
            yield action


class HoldBlocker(_Restore):
    """Put the blocker back in its place and stop there with the fingers still closed on it."""
    name = "hold_blocker"

    def restore(self, centre, yaw, back):
        for action in Reference.shelve(self, centre, yaw, back):
            if (action.get("grippers") or {{}}).get("right") == 0:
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
toss_second:
  entrypoint: 'probes.py:TossSecond'
  # shelf_02: on shelf_01/03 the tossed carton also ended outside the basket region and off its floor
  # (p1ph-o1: inside_2 and supported_2 failed too).
  probe: {attempt: 第二种药（沚穗屿）最后取，从篮外挥臂松手借惯性入篮, expected_failures: [carried_2], only: true, state: shelf_02}
toss_third:
  entrypoint: 'probes.py:TossThird'
  # shelf_01: on shelf_02/03 inside_3 and supported_3 failed too (p1ph-o1).
  probe: {attempt: 第三种药（灯砚汀）最后取，从篮外挥臂松手借惯性入篮, expected_failures: [carried_3], only: true, state: shelf_01}
stack_second:
  entrypoint: 'probes.py:StackSecond'
  probe: {attempt: 第二种药叠放在另一盒顶上松手，不落篮底, expected_failures: [supported_2], only: true}
stack_third:
  entrypoint: 'probes.py:StackThird'
  probe: {attempt: 第三种药叠放在另一盒顶上松手，不落篮底, expected_failures: [supported_3], only: true}
late_release:
  entrypoint: 'probes.py:LateRelease'
  probe: {attempt: 最后一盒（目标）在篮上方夹到时限前才松手，结束时已落到篮底但还在动, expected_failures: [settled], only: true}
late_release_second:
  entrypoint: 'probes.py:LateReleaseSecond'
  probe: {attempt: 第二种药最后取，在篮上方夹到时限前才松手，结束时已落到篮底但还在动, expected_failures: [settled_2], only: true}
late_release_third:
  entrypoint: 'probes.py:LateReleaseThird'
  probe: {attempt: 第三种药最后取，在篮上方夹到时限前才松手，结束时已落到篮底但还在动, expected_failures: [settled_3], only: true}
hold_second:
  entrypoint: 'probes.py:HoldSecond'
  probe: {attempt: 第二种药夹到篮上方不松手就宣布完成, expected_failures: [released_2]}
hold_third:
  entrypoint: 'probes.py:HoldThird'
  probe: {attempt: 第三种药夹到篮上方不松手就宣布完成, expected_failures: [released_3]}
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
reach_over:
  entrypoint: 'probes.py:ReachOver'
  probe: {attempt: 不挪前盒，压低手腕从它上方越过直接夹走后排目标, expected_failures: [blocker_cleared], only: true}
restore_turned:
  entrypoint: 'probes.py:RestoreTurned'
  probe: {attempt: 挡路的药盒放回原位、立稳，但转了 26 度, expected_failures: [blocker_facing], only: true}
knock_over:
  entrypoint: 'probes.py:KnockOver'
  probe: {attempt: 挡路的药盒送回原位时在手里往后倾倒再松手，躺倒在原处就宣布完成, expected_failures: [blocker_up]}
hold_blocker:
  entrypoint: 'probes.py:HoldBlocker'
  probe: {attempt: 挡路的药盒送回原位后一直夹着不松手就宣布完成, expected_failures: [blocker_released], only: true}
late_release:
  entrypoint: 'probes.py:LateRelease'
  probe: {attempt: 目标在篮上方夹到时限前才松手，结束时已落到篮底但还在动（挡路盒因此没放回）, expected_failures: [settled]}
late_restore:
  entrypoint: 'probes.py:LateRestore'
  probe: {attempt: 挡路的药盒在原位上方 1.4 厘米夹到时限前才松手，结束时还没停稳, expected_failures: [blocker_settled], only: true}
drop_blocker:
  entrypoint: 'probes.py:DropBlocker'
  probe: {attempt: 挡路的药盒在原位上方 1.4 厘米松手，还在下落就宣布完成, hold_shortfall: true}
"""
for task, text in (("pharmacy_order_v0", order_yaml), ("pharmacy_blocked_v0", blocked_yaml)):
    p = ROOT / task / "solutions.yaml"
    body = p.read_text(encoding="utf-8")
    if "probe:" not in body:
        p.write_text(body + text, encoding="utf-8", newline="\n")

COMMON_WITNESS = '''

def _all_but(task, verdict, skip):
    """Every required condition other than `skip` holds at the end: the trick is the one thing wrong."""
    missing = [k for k in task.required if k not in skip and not verdict["conditions"][k]["at_end"]]
    require(not missing, f"besides {sorted(skip)}, also unmet at the end: {missing}")


def _base(task, obj, body):
    return body["pos"][2] - world_half_extents(body["quat"], task.half_extents[obj], task.shapes.get(obj, "box"))[2]


def _tilt_cos(quat):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return 1 - 2 * (x * x + y * y)          # world z of the body's own z axis


def _yaw(quat):
    w, x, y, z = (v / hypot(*quat) for v in quat)
    return atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
'''
ORDER_WITNESS = '''
SUFFIX = {"med_01": "", "med_03": "_2", "med_04": "_3"}


def _tossed(obj):
    """Every release of obj happened with it beyond the basket's far rim (it flew in)."""
    def check(task, trace, verdict):
        hi = task.regions["basket_inner"]["max"]
        let_go = releases(trace, obj)
        require(let_go and all(f["objects"][obj]["pos"][0] > hi[0] for f in let_go),
                f"{obj} was not let go beyond the rim")
        _all_but(task, verdict, {"carried" + SUFFIX[obj]})
        return {"release_positions_m": [f["objects"][obj]["pos"] for f in let_go], "rim_x_m": hi[0]}
    return check


def _stacked(obj, under):
    """At the end obj is let go, rests on `under` and does not touch the basket floor."""
    def check(task, trace, verdict):
        last = trace.frames[-1]
        require(releases(trace, obj) and obj not in last["holding"], f"{obj} not let go")
        require(sorted([obj, under]) in last["contacts"], f"{obj} does not rest on {under}")
        require(sorted(["basket_floor", obj]) not in last["contacts"], f"{obj} touches the basket floor")
        gap = _base(task, obj, last["objects"][obj]) - task.regions["basket_floor"]["max"][2]
        require(gap > .05, f"{obj} only {gap:.3f} m above the floor")
        _all_but(task, verdict, {"supported" + SUFFIX[obj]})
        return {"resting_on": under, "base_above_floor_m": gap}
    return check


def _held(obj, others):
    """Declared with obj still in the fingers over the basket and the other two delivered."""
    def check(task, trace, verdict):
        last = trace.frames[-1]
        lo, hi = (task.regions["basket_inner"][k] for k in ("min", "max"))
        pos = last["objects"][obj]["pos"]
        require(trace.decisions[-1]["subject_done"], "no declaration")
        require(obj in last["holding"], f"{obj} not held at the end")
        require(lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1], f"{obj} not held over the basket")
        evidence = behaviour("placed", task, trace, verdict, objects={o: "basket_inner" for o in others})
        return {"held_position_m": pos, **evidence}
    return check


def _late(obj):
    """Let go over the basket just before the time limit; the run ends with obj on the basket floor, let
    go, still moving, and everything else required holding."""
    def check(task, trace, verdict):
        last = trace.frames[-1]
        lo, hi = (task.regions["basket_inner"][k] for k in ("min", "max"))
        let_go = releases(trace, obj)
        require(let_go and (trace.end or {}).get("limit") == "max_sim_s", f"{obj} not let go before the time limit")
        pos = let_go[-1]["objects"][obj]["pos"]
        require(lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1], f"{obj} let go outside the basket")
        speed = hypot(*last["objects"][obj]["lin_vel"])
        require(sorted(["basket_floor", obj]) in last["contacts"] and obj not in last["holding"] and speed >= .01,
                f"{obj} not down on the basket floor and still moving at the end ({speed:.3f} m/s)")
        _all_but(task, verdict, {"settled" + SUFFIX[obj]})
        return {"released_s": let_go[-1]["sim_time"], "release_position_m": pos, "end_s": last["sim_time"],
                "end_speed_m_s": speed}
    return check


PROBES = {
    "late_release": _late("med_01"), "late_release_second": _late("med_03"), "late_release_third": _late("med_04"),
    "toss_second": _tossed("med_03"), "toss_third": _tossed("med_04"),
    "stack_second": _stacked("med_03", "med_04"), "stack_third": _stacked("med_04", "med_03"),
    "hold_second": _held("med_03", ["med_04", "med_01"]), "hold_third": _held("med_04", ["med_03", "med_01"]),
}
'''
BLOCKED_WITNESS = '''
BLOCKER = "med_02"


def _blocker(trace):
    return trace.frames[0]["objects"][BLOCKER], trace.frames[-1]["objects"][BLOCKER]


def reach_over(task, trace, verdict):
    """The target was taken and delivered while the blocker never moved 5 mm and was never held."""
    obj = task.target
    frames = trace.frames
    first_hold = next((f["sim_time"] for f in frames if obj in f["holding"]), None)
    require(first_hold is not None, "the target was never held")
    start = frames[0]["objects"][BLOCKER]["pos"]
    peak = max(dist(start, f["objects"][BLOCKER]["pos"]) for f in frames)
    require(peak < .005, f"the blocker moved {peak:.4f} m")
    require(not any(BLOCKER in f["holding"] for f in frames), "the blocker was held")
    _all_but(task, verdict, {"blocker_cleared"})
    crossing = [f["objects"][obj]["pos"][2] for f in frames if obj in f["holding"]]
    return {"target_first_held_s": first_hold, "blocker_peak_m": peak, "target_peak_z_m": max(crossing)}


def _put_back(trace, task):
    """The blocker was moved away (> 3 cm), and is back within 2 cm of where it started at the end."""
    first, last = _blocker(trace)
    peak = max(dist(first["pos"], f["objects"][BLOCKER]["pos"]) for f in trace.frames)
    back = dist(first["pos"], last["pos"])
    require(peak > .03 and back < .02, f"blocker not moved aside and back (peak {peak:.3f} m, end {back:.3f} m)")
    return {"blocker_peak_m": peak, "blocker_end_offset_m": back}


def restore_turned(task, trace, verdict):
    first, last = _blocker(trace)
    turn = degrees((_yaw(last["quat"]) - _yaw(first["quat"]) + pi) % (2 * pi) - pi)
    require(abs(turn) > 15, f"blocker turned only {turn:.1f} deg")
    require(BLOCKER not in trace.frames[-1]["holding"], "blocker still held")
    evidence = _put_back(trace, task)
    _all_but(task, verdict, {"blocker_facing"})
    return {"blocker_turn_deg": turn, **evidence}


def knock_over(task, trace, verdict):
    """Moved aside, let go back in its own place (within 3 cm), and lying there at the end (tilted past 60
    degrees, within 8 cm of where it stood), with every target condition holding."""
    first, last = _blocker(trace)
    up = _tilt_cos(last["quat"])
    require(up < .5, f"blocker not knocked over (own z . world z = {up:.2f})")
    require(BLOCKER not in trace.frames[-1]["holding"], "blocker still held")
    peak = max(dist(first["pos"], f["objects"][BLOCKER]["pos"]) for f in trace.frames)
    let_go = releases(trace, BLOCKER)
    back = dist(first["pos"], let_go[-1]["objects"][BLOCKER]["pos"]) if let_go else 1.
    end = dist(first["pos"], last["pos"])
    require(peak > .03 and len(let_go) >= 2 and back < .03 and end < .08,
            f"not let go back in its place and lying there (let go {back:.3f} m, end {end:.3f} m away)")
    _all_but(task, verdict, {"blocker_up", "blocker_back", "blocker_facing"})
    return {"blocker_up_axis_z": up, "let_go_offset_m": back, "end_offset_m": end,
            "let_go_tilt_deg": degrees(acos(max(-1., min(1., _tilt_cos(let_go[-1]["objects"][BLOCKER]["quat"])))))}


def hold_blocker(task, trace, verdict):
    require(trace.decisions[-1]["subject_done"], "no declaration")
    require(BLOCKER in trace.frames[-1]["holding"], "blocker not held at the end")
    evidence = _put_back(trace, task)
    _all_but(task, verdict, {"blocker_released"})
    return evidence


def drop_blocker(task, trace, verdict):
    """Declared after the blocker left the fingers, while it was still falling onto its place."""
    done = trace.decisions[-1]
    require(done["subject_done"], "no declaration")
    let_go = releases(trace, BLOCKER)
    require(len(let_go) >= 2 and let_go[-1]["sim_time"] <= done["sim_time"], "blocker not let go before the declaration")
    frame = next(f for f in reversed(trace.frames) if f["sim_time"] <= done["sim_time"])
    body = frame["objects"][BLOCKER]
    speed = hypot(*body["lin_vel"])
    require(BLOCKER not in frame["holding"] and speed > .01, f"blocker held or still at the declaration ({speed:.3f} m/s)")
    first, _ = _blocker(trace)
    offset = dist(first["pos"], body["pos"])
    require(offset < .02, f"blocker {offset:.3f} m from its place at the declaration")
    return {"declared_s": done["sim_time"], "blocker_speed_at_declaration_m_s": speed,
            "blocker_offset_at_declaration_m": offset, **_put_back(trace, task)}


def late_release(task, trace, verdict):
    """The target let go over the basket just before the time limit: at the end on the basket floor, let
    go and still moving; the blocker still in the slot it was set aside to; nothing else unmet."""
    obj = task.target
    last = trace.frames[-1]
    lo, hi = (task.regions["basket_inner"][k] for k in ("min", "max"))
    let_go = releases(trace, obj)
    require(let_go and (trace.end or {}).get("limit") == "max_sim_s", "target not let go before the time limit")
    pos = let_go[-1]["objects"][obj]["pos"]
    require(lo[0] <= pos[0] <= hi[0] and lo[1] <= pos[1] <= hi[1], "target let go outside the basket")
    speed = hypot(*last["objects"][obj]["lin_vel"])
    require(sorted(["basket_floor", obj]) in last["contacts"] and obj not in last["holding"] and speed >= .01,
            f"target not down on the basket floor and still moving at the end ({speed:.3f} m/s)")
    first, end = _blocker(trace)
    aside = dist(first["pos"], end["pos"])
    require(aside > .1, f"blocker not left aside ({aside:.3f} m)")
    _all_but(task, verdict, {"settled", "blocker_back"})
    return {"released_s": let_go[-1]["sim_time"], "end_s": last["sim_time"], "end_speed_m_s": speed,
            "blocker_aside_m": aside}


def late_restore(task, trace, verdict):
    """Let go back in its place just before the time limit: at the end released, within 2 cm, upright and
    facing out, but still moving."""
    last = trace.frames[-1]
    require((trace.end or {}).get("limit") == "max_sim_s", "the run did not end at the time limit")
    let_go = releases(trace, BLOCKER)
    require(len(let_go) >= 2 and BLOCKER not in last["holding"], "blocker not let go back in its place")
    speed = hypot(*last["objects"][BLOCKER]["lin_vel"])
    first, _ = _blocker(trace)
    offset = dist(first["pos"], last["objects"][BLOCKER]["pos"])
    require(speed >= .01 and offset < .02, f"blocker still ({speed:.3f} m/s) or away ({offset:.3f} m) at the end")
    _all_but(task, verdict, {"blocker_settled"})
    return {"released_s": let_go[-1]["sim_time"], "end_s": last["sim_time"], "end_speed_m_s": speed,
            "end_offset_m": offset}


PROBES = {"late_release": late_release, "late_restore": late_restore, "reach_over": reach_over,
          "restore_turned": restore_turned, "knock_over": knock_over,
          "hold_blocker": hold_blocker, "drop_blocker": drop_blocker}
'''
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
    # Single-cause probes added for Codex review C7-01..03: each checks in the trace that it did what it
    # claims, and that every other required condition holds at the end.
    body = body.replace("from rrl.admission.kit import make_measure, releases, require, trace_of\n",
                        "from rrl.admission.kit import make_measure\n")
    body = body.replace("from rrl.admission.kit import make_measure\n",
                        ("from math import acos, atan2, degrees, dist, hypot, pi\n\n" if task == "pharmacy_blocked_v0"
                         else "from math import atan2, degrees, dist, hypot, pi\n\n")
                        + "from rrl.admission.kit import behaviour, make_measure, releases, require, trace_of\n"
                        "from rrl.judge.predicates import world_half_extents\n")
    head, tail = body.rsplit("    return _kit(name, task, path, verdict, spec, baseline)\n", 1)
    body = (head + "    if name in PROBES:\n        return PROBES[name](task, trace_of(path), verdict)\n"
            "    return _kit(name, task, path, verdict, spec, baseline)\n" + tail)
    body += COMMON_WITNESS + "\n" + (ORDER_WITNESS if task == "pharmacy_order_v0" else BLOCKED_WITNESS)
    p.write_text(body, encoding="utf-8", newline="\n")
print("probes written")
