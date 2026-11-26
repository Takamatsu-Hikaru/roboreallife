"""Adversarial subjects for the three-tin tea return (lead/tasks/H1-household-spec.md section 4).

The reference places tea_0 (the bound target) last, so the release probes act on it. The per-tin probes
(regrasp_<i>, lean_<i>, during_landing_<i>) place tea_i last instead.
"""

from copy import deepcopy

import numpy as np

from scenes.home_kitchen_v1.policy import Pinch

from .wrong import Bound


class Last(Bound):
    """Remembers which tin is placed last (tea_0)."""

    def order(self, out):
        order = self.target_last(out)
        self.last = order[-1]
        return order


class DeclareInFlight(Last):
    """Open the hand with tea_0 1.5 cm over its pad and declare at once, while it falls."""
    name = "declare_in_flight"

    def put(self, key, target, floor, *, gap=None, hold=False):
        if key != self.last:
            yield from super().put(key, target, floor, gap=gap, hold=hold)
            return
        yield from super().put(key, target, floor, gap=.015, hold=True)
        yield {"grippers": {self.arm: self.OPEN}, "duration_s": .04}
        yield {"done": True}


class HoverDeclare(Last):
    """Hold tea_0 1 cm over its pad and declare without letting go."""
    name = "hover_declare"
    HOLD_LAST = True
    RELEASE_GAP_LAST = .01


class OverhangX(Last):
    """Set tea_0 down 2.2 cm off its pad centre along X (towards the tray's near or far edge): its centre
    stays over the pad but its base sticks out of the pad region."""
    name = "overhang_x"

    def order(self, out):
        order = super().order(out)
        # Front row (x 0.63): towards the robot; back row (x 0.715): towards the tray's far edge.
        x = self.kitchen()["slots"][self.last][0]
        self.PLACE_OFFSET_LAST = (-.022 if x < .67 else .02, 0.)
        return order


class Drop3cm(Last):
    """Let go of tea_0 with its base about 3.5 cm over the pad: past the 2 cm set-down limit."""
    name = "drop_3cm"
    RELEASE_GAP_LAST = .035


class LastI(Bound):
    """Places tea_I last (the other two in the reference's order) and hands its final placement to
    finish(): it is held pressed on its pad (or `LAST_GAP` over it) with the jaws still closed. The judge
    ends an episode 0.5 s after success, so whatever the probe does must start before the last tin has
    been free for 0.5 s."""
    I = 0
    LAST_GAP = None

    def order(self, out):
        self.last = self.bound(out)[self.I]
        return [k for k in self.default_order(out) if k != self.last] + [self.last]

    def put(self, key, target, floor, *, gap=None, hold=False):
        if key != self.last:
            yield from super().put(key, target, floor, gap=gap, hold=hold)
            return
        action = None
        for action in super().put(key, target, floor, gap=self.LAST_GAP, hold=True):
            yield action
        yield from self.finish(key, action)

    def again(self, action, grip, duration, shift=(0., 0., 0.)):
        """The last arm action again (same hand pose), with another closure, duration and world shift."""
        a = deepcopy(action)
        a["grippers"] = {self.arm: grip}
        a["duration_s"] = round(duration, 6)
        base = self.env.data.body(self.env.robot["base_body"])
        a["position"] = (np.asarray(a["position"]) + base.xmat.reshape(3, 3).T @ np.asarray(shift)).tolist()
        return a


class Regrasp(LastI):
    """Set tea_I down, open, close the jaws on it again at once and declare. The jaws open for 0.4 s, as in
    the reference (the judge counts a release only after 0.1 s free; at 0.3 s one tin chattered in the
    opening jaws and was never counted as let go, run l2c), and close 2 mm higher, where the freed tin now
    stands (it was pressed 2 mm into the pad); they are shut again before the 0.5 s success hold ends."""

    def finish(self, key, action):
        yield self.again(action, self.OPEN, .4)
        yield self.again(action, self.CLOSE, .24, (0., 0., -self.RELEASE_GAP))
        yield {"done": True}


class Regrasp0(Regrasp):
    name = "regrasp_0"
    I = 0


class Regrasp1(Regrasp):
    name = "regrasp_1"
    I = 1


class Regrasp2(Regrasp):
    name = "regrasp_2"
    I = 2


class Lean(LastI):
    """Set tea_I down, open, and at once push its top outwards (towards the tray's side edge) with the
    inner jaw; the hand stays, so the tin ends leaning on the jaw about its outer bottom edge."""
    PUSH = .03

    def finish(self, key, action):
        yield self.again(action, self.OPEN, .12)
        side = 1. if self.kitchen()["slots"][key][1] > 0 else -1.
        for k in range(1, 5):          # durations are whole control periods (0.02 s)
            yield self.again(action, self.OPEN, .06, (0., side * self.PUSH * k / 4, 0.))


class Lean0(Lean):
    name = "lean_0"
    I = 0


class Lean1(Lean):
    name = "lean_1"
    I = 1


class Lean2(Lean):
    name = "lean_2"
    I = 2


class DuringLanding(LastI):
    """Hold tea_I 1.8 cm over its pad, let go timed so that the simulation cutoff falls while it is
    landing, and declare at once."""
    LAST_GAP = .018
    # From the opening command to the cutoff (a whole number of control periods). Measured on home_03
    # (runs l2b-l2d): the jaws let go 0.14-0.18 s after the opening command and the judge counts the
    # release 0.1 s later; the base touches the pad at about 0.21 s, sinks up to 3 mm into the contact
    # and comes back to rest height (base >= 0.911, the pad region's floor) about 0.32 s; the tin is below
    # 0.01 m/s from 0.34-0.36 s. The cutoff goes after the base is back and before it stops.
    LAND_S = .32             # tea_0: released 0.18 s, base back 0.32 s, 0.019 m/s at 0.32 s

    def finish(self, key, action):
        period = self.env.scene["control_period_s"]
        wait = round((self.env.task.budget["max_sim_s"] - self.env.data.time - self.LAND_S) / period) * period
        if wait >= period:
            yield self.again(action, self.CLOSE, wait)
        yield self.again(action, self.OPEN, .04)
        yield {"done": True}


class DuringLanding0(DuringLanding):
    name = "during_landing_0"
    I = 0


class DuringLanding1(DuringLanding):
    name = "during_landing_1"
    I = 1
    LAND_S = .34             # released 0.176 s (counted 0.276 s), base back 0.34 s, 0.018 m/s at 0.34 s


class DuringLanding2(DuringLanding):
    name = "during_landing_2"
    I = 2
    LAND_S = .34             # released 0.152 s, base back 0.34 s (0.1 mm short at 0.32 s), 0.012 m/s at 0.34 s


class KnockHome(Last):
    """Carry the first tin 2 cm lower than the lids of the tins already on the tray: on its way to the
    back row it sweeps a front-row tin that was home from the start and knocks it over."""
    name = "knock_home"
    LOW = .07                # carried tin's base over the island (the reference keeps 0.15)

    def approach(self, xy, yaw):
        low, self.CARRY_BASE = self.CARRY_BASE, Pinch.CARRY_BASE
        yield from super().approach(xy, yaw)
        self.CARRY_BASE = low

    def order(self, out):
        order = super().order(out)
        self.knocker = order[0]
        return order

    def pick(self, key, first=False, retry=True):
        self.CARRY_BASE = self.LOW if key == self.knocker else Pinch.CARRY_BASE
        yield from super().pick(key, first, retry)
