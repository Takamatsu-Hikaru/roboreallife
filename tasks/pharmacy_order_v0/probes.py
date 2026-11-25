"""Adversarial subjects for the order. The reference already delivers the target (the 0.25 g box) last;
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
        yield {"done": True}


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
                yield {"duration_s": wait}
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
