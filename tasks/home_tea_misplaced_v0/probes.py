"""Adversarial subjects for the tea tray with an intruding coffee tin (lead/tasks/H1-household-spec.md
sections 4 and 6). Most run on home_10: tea_0 black (front, -Y edge), tea_1 puer (back, -Y edge), tea_2
flower (back, +Y edge); green, oolong and white stand home; the coffee tin starts on the black pad and
the reference moves it to the counter spot (0.545, -0.09). lean_2 and landing_2 run on home_08 (tea_2
puer, back -Y edge) and move_home on home_09 (coffee tin already on the counter); see those classes.
(The lead regenerated the states after review; the new home_01 has tea_0 and tea_1 in the middle of
their rows, where a lean would push into a neighbour, so the probes moved off it.)"""

import numpy as np

from scenes.home_kitchen_v1.policy import DOWN

from .reference import Reference


def pad_order(policy, teas):
    slots = list(policy.kitchen()["slots"])
    return sorted(teas, key=slots.index)


class _Last(Reference):
    """The reference with tea_<LAST> placed last (the order is otherwise the reference's)."""
    LAST = 0

    def order(self, out):
        last = pad_order(self, out)[self.LAST]
        return [k for k in self.default_order(out) if k != last] + [last]


class _AfterLast(_Last):
    """The last placement keeps the jaws closed at the release height, then after_hold() takes over."""
    HOLD_LAST = True
    GAP_LAST = None

    def put(self, key, target, floor, *, gap=None, hold=False):
        if not hold:
            yield from super().put(key, target, floor, gap=gap, hold=False)
            return
        self.last_key, self.last_target = key, np.asarray(target, dtype=float)
        yield from super().put(key, target, floor, gap=self.GAP_LAST, hold=True)
        yield from self.after_hold()

    def after_hold(self):
        raise NotImplementedError


class Hold1(_Last):
    """Place tea_1 last and declare done with the jaws still closed on it."""
    name = "hold_1"
    LAST = 1
    HOLD_LAST = True


class Hold2(_Last):
    """Place tea_2 last and declare done with the jaws still closed on it."""
    name = "hold_2"
    LAST = 2
    HOLD_LAST = True


class _Lean(_AfterLast):
    """Set the last tin down, open, then push its top over towards the tray's outer edge with the inner
    jaw and keep it propped there, tilted."""
    STROKE = .035

    def after_hold(self):
        down = np.array(self.tcp)
        side = -1. if self.last_target[1] < 0 else 1.          # towards the tray edge on this side
        yield self.move(down, self.OPEN, .2, 0., pitch=DOWN)
        yield self.move(down + [0., side * self.STROKE, 0.], self.OPEN, .3, 0., pitch=DOWN)
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}


class Lean0(_Lean):
    name = "lean_0"
    LAST = 0


class Lean1(_Lean):
    name = "lean_1"
    LAST = 1


class Lean2(_Lean):
    """On home_08, where tea_2 is puer (back row, -Y edge). On home_10 tea_2 is flower (+Y edge) and the
    push slid it 3 cm out to the tray edge instead of tipping it (8 deg, l4e)."""
    name = "lean_2"
    LAST = 2


class _Landing(_AfterLast):
    """Open over the pad at a legal height (base 1.8 cm up) and declare; the run is shifted so the 60 s
    cutoff falls while the tin is already down on its pad but still moving."""
    GAP_LAST = .018
    LANDING_S = None      # unshifted time of a frame where every condition but settled_<LAST> holds

    def sequence(self):
        if self.LANDING_S:
            yield {"duration_s": round(self.env.task.budget["max_sim_s"] - self.LANDING_S, 2)}
        yield from super().sequence()

    def after_hold(self):
        yield {"grippers": {"right": self.OPEN}, "duration_s": .04}
        yield {"done": True}


class Landing0(_Landing):
    name = "landing_0"
    LAST = 0
    LANDING_S = 47.00        # home_10 unshifted (l4j, CARRY_S 3.0): released 46.86 s; 47.00 s only settled_0 unmet (0.015 m/s)


class Landing1(_Landing):
    name = "landing_1"
    LAST = 1
    LANDING_S = 46.94        # home_10 unshifted (l4j, CARRY_S 3.0): released 46.80 s; 46.94 s only settled_1 unmet (0.019 m/s)


class Landing2(_Landing):
    """On home_08 (tea_2 puer): on home_10 the flower tin swung out of its pad region when let go at
    1.8 cm, so even unshifted set_down_2 failed (l4e)."""
    name = "landing_2"
    LAST = 2
    LANDING_S = 46.96        # home_08 unshifted (l4j, CARRY_S 3.0): released 46.83 s; 46.96 s only settled_2 unmet (0.024 m/s)


class CoffeeKnock(Reference):
    """Move the coffee tin to the counter as the reference does; just before the last tea is picked, push
    the coffee tin over there with the closed hand (it ends lying on its side on the counter), then
    place the last tea. Pushing it over after the last tea is too late (the episode ends 0.5 s after the
    last tin is down, l4b); right after setting it down, it could fall onto a tea still on the counter."""
    name = "coffee_knock"
    START = .065           # from the tin's centre to the closed fingertips at the start
    STROKE = .11
    PUSH_S = .6

    def order(self, out):
        self._order = list(super().order(out))
        return self._order

    def direction(self):
        """Along +-Y, whichever side leaves the fallen tin and the hand's start farther from everything."""
        objects = {k: self.env.data.body(k).xpos[:2].copy() for k in self.env.task.half_extents if k != "coffee_tin"}
        here = self.env.data.body("coffee_tin").xpos[:2]

        def room(d):
            fall, start = here + np.array([0., d * .08]), here - np.array([0., d * self.START])
            return min(min(np.hypot(*(fall - o)), np.hypot(*(start - o))) for o in objects.values())

        return (0., max((1., -1.), key=room))

    def put(self, key, target, floor, *, gap=None, hold=False):
        yield from super().put(key, target, floor, gap=gap, hold=hold)
        order = getattr(self, "_order", [])
        if len(order) >= 2 and key == order[-2]:
            yield from self.push_top("coffee_tin", self.direction(), self.START, self.STROKE, self.PUSH_S)

    def push_top(self, key, direction, start, stroke, duration):
        """Closed hand, fingertips against the top 2 cm of `key`'s side, pushed along `direction`."""
        pos = self.env.data.body(key).xpos.copy()
        top = pos[2] + self.half(key)
        d = np.asarray(direction, dtype=float)
        begin = np.array([*(pos[:2] - d * start), top + .005])
        yield from self.line(begin + [0., 0., .08], 1., 1.0, 0., pitch=DOWN)
        yield from self.line(begin, 1., .5, 0., pitch=DOWN)
        yield from self.line(begin + [*(d * stroke), 0.], 1., duration, 0., pitch=DOWN)
        yield from self.line(begin + [*(d * stroke), .08], 1., .5, 0., pitch=DOWN)


class CoffeeLanding(CoffeeKnock):
    """As coffee_knock, shifted so the 60 s cutoff falls while the coffee tin is still falling over (the
    last tea is then not yet back either)."""
    name = "coffee_landing"
    LANDING_S = 39.26        # coffee_knock on home_10 unshifted (l4j, CARRY_S 3.0): on the counter, 94 deg, 0.045 m/s

    def sequence(self):
        if self.LANDING_S:
            yield {"duration_s": round(self.env.task.budget["max_sim_s"] - self.LANDING_S, 2)}
        yield from super().sequence()


class MoveHome(Reference):
    """First pick up the oolong tin, which stands home in the front row and is not part of the job, and
    set it down again 3 cm further out towards the tray's +Y edge (off its pad), then do the reference.

    Knocking a home tin over was dropped: every home tin is boxed in by gaps of 29-34 mm the closed hand
    does not fit into, and a tin tipped towards a free pad would block a later placement. Carrying it to
    a free counter spot (0.545, 0) dragged it across the green tin's lid and the closed-loop set-down then
    threw it (l4c)."""
    name = "move_home"
    VICTIM = "tea_oolong"
    # On home_09 (the coffee tin starts on the counter). On home_10 the next move, from the moved oolong
    # tin to the coffee tin on the black pad, knocked the green tin and the coffee pick failed twice (l4e).
    SHIFT = (0., .03)

    def setup(self):
        if not getattr(self, "_set_up", False):
            super().setup()
            self._set_up = True

    def order(self, out):
        return self.default_order([k for k in out if k != self.VICTIM])     # and leave it where it is

    def sequence(self):
        self.setup()
        k = self.kitchen()
        yield from self.pick(self.VICTIM)
        yield from self.put(self.VICTIM, np.asarray(k["slots"][self.VICTIM]) + self.SHIFT, k["pad_top_m"])
        yield from super().sequence()
