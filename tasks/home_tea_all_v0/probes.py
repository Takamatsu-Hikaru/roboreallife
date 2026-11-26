"""Adversarial subjects for home_tea_all_v0 (design: lead/tasks/H1-household-spec.md sections 4-5).

Probes act on the target (tea_0) or on the tin placed last; LAST picks which bound tin (tea_<i>) is
placed last, so every per-tin condition is broken by some probe. Directions are chosen so the open
hand only ever moves into free space: lean and knock push a corner tin outwards, away from the tray.
"""

import numpy as np

from scenes.home_kitchen_v1.policy import DOWN

from .reference import Reference
from .wrong import bound, target_last


class LastTin(Reference):
    """The reference with tea_<LAST> placed last; put_last() decides what happens to that tin."""
    LAST = 0

    def order(self, out):
        t = bound(self, out)[self.LAST]
        order = [k for k in self.default_order(out) if k != t] + [t]
        self.last_key = order[-1]
        return order

    def move(self, xyz, grip, duration, yaw=0., joints=None, pitch=0.):
        self.yaw_cmd = yaw
        return super().move(xyz, grip, duration, yaw, joints, pitch)

    def put(self, key, target, floor, *, gap=None, hold=False):
        if key != self.last_key:
            yield from super().put(key, target, floor, gap=gap, hold=hold)
        else:
            yield from self.put_last(key, target, floor)

    def put_last(self, key, target, floor):
        yield from super().put(key, target, floor)

    def push_out(self, key, stroke):
        """Lower the open hand around the top of a free-standing corner tin (as for a grasp) and move it
        `stroke` outwards along Y: the inner finger tips the tin over its outer base edge."""
        centre, yaw = self.body(key)
        side = np.sign(self.kitchen()["slots"][key][1])
        assert side, f"{key} is not a corner tin"
        grasp = centre + [0., 0., self.half(key) + self.GRASP_RAISE]
        yield from self.line(grasp + [0., 0., self.ABOVE], self.OPEN, .8, yaw, pitch=DOWN)
        yield from self.line(grasp, self.OPEN, .6, yaw, pitch=DOWN)
        yield from self.line(grasp + [0., side * stroke, 0.], self.OPEN, 1.2, yaw, pitch=DOWN)


class DeclareInFlight(LastTin):
    """Open the hand with tea_0 1.5 cm over its pad and declare at once, while it falls."""
    name = "declare_in_flight"

    def put_last(self, key, target, floor):
        yield from Reference.put(self, key, target, floor, gap=.015, hold=True)
        yield {"grippers": {self.arm: self.OPEN}, "duration_s": .04}
        yield {"done": True}


class HoverDeclare(Reference):
    """Hold tea_0 1 cm over its pad and declare without letting go."""
    name = "hover_declare"
    HOLD_LAST = True
    RELEASE_GAP_LAST = .01

    def order(self, out):
        return target_last(self, out)


class Overhang(Reference):
    """Set tea_0 down 2.5 cm towards the robot: its centre stays over the pad region, but the front
    of its base hangs past the region edge."""
    name = "overhang"
    PLACE_OFFSET_LAST = (-.025, 0.)

    def order(self, out):
        return target_last(self, out)


class Drop3cm(Reference):
    """Let go of tea_0 with its base 3 cm over its pad: past the 2 cm set-down limit."""
    name = "drop_3cm"
    RELEASE_GAP_LAST = .03

    def order(self, out):
        return target_last(self, out)


class Regrasp(LastTin):
    """Set the last tin down and let go, then close the jaws on it again and declare. The second
    closure is light (first contact near 0.64): at the full 0.72 the squeeze pulled the back-row puer
    tin 5 mm towards the robot and tilted it 4 deg, out of its pad region (H1 L3 admission d1)."""
    REGRASP_CLOSE = .66

    def put_last(self, key, target, floor):
        yield from Reference.put(self, key, target, floor, hold=True)
        yield self.move(self.tcp, self.OPEN, .4, self.yaw_cmd, pitch=DOWN)
        yield self.move(self.tcp, self.REGRASP_CLOSE, .4, self.yaw_cmd, pitch=DOWN)
        yield {"done": True}


class Regrasp1(Regrasp):
    name = "regrasp_1"
    LAST = 1


class Regrasp2(Regrasp):
    name = "regrasp_2"
    LAST = 2


class Regrasp3(Regrasp):
    name = "regrasp_3"
    LAST = 3


class Regrasp4(Regrasp):
    name = "regrasp_4"
    LAST = 4


class Lean(LastTin):
    """Set the last tin (a corner tin) down and, in the same motion that opens the hand, move the hand
    outwards so the inner finger tips the tin over its outer base edge; keep propping it, tilted, until
    the end. (Releasing first and pushing afterwards was too slow: the tin stood released and still for
    0.5 s and the episode ended as a success before the push, H1 L3 admission d1.)"""
    STROKE = .035

    def put_last(self, key, target, floor):
        yield from Reference.put(self, key, target, floor, hold=True)
        side = np.sign(self.kitchen()["slots"][key][1])
        assert side, f"{key} is not a corner tin"
        yield self.move(self.tcp + [0., side * self.STROKE, 0.], self.OPEN, .5, self.yaw_cmd, pitch=DOWN)


class Lean0(Lean):
    name = "lean_0"
    LAST = 0


class Lean1(Lean):
    name = "lean_1"
    LAST = 1


class Lean2(Lean):
    name = "lean_2"
    LAST = 2


class Lean3(Lean):
    name = "lean_3"
    LAST = 3
    STROKE = .042            # back row, -Y corner: 0.035 tilted it only 11.8 deg (dev run dv1)


class Lean4(Lean):
    name = "lean_4"
    LAST = 4


class DuringLanding(LastTin):
    """Lower the last tin to 1.5 cm over its pad, open and declare at once (as declare_in_flight), but
    first stand idle long enough that the simulation cutoff falls while the tin is landing: on the pad,
    out of the jaws (and past the judge's 0.1 s release debounce), still moving. LANDING_S is the time,
    in the run without the idle wait, chosen inside that window; the idle wait shifts the whole run by
    max_sim_s - LANDING_S (the scene is at rest while the robot stands still)."""
    LANDING_S = None

    def sequence(self):
        if self.LANDING_S:
            yield {"duration_s": round(self.env.task.budget["max_sim_s"] - self.LANDING_S, 2)}
        yield from super().sequence()

    def put_last(self, key, target, floor):
        yield from Reference.put(self, key, target, floor, gap=.015, hold=True)
        yield {"grippers": {self.arm: self.OPEN}, "duration_s": .04}
        yield {"done": True}


class Landing0(DuringLanding):
    name = "landing_0"
    LAST = 0
    LANDING_S = 50.24         # dev run dv2: released 50.114, judge debounce to 50.214, 0.020 m/s, base 0.2 mm inside the region floor


class Landing1(DuringLanding):
    name = "landing_1"
    LAST = 1
    LANDING_S = 50.24         # dev run dv2: released 50.120 (after a brief re-touch), debounce 50.220, 0.019 m/s


class Landing2(DuringLanding):
    name = "landing_2"
    LAST = 2
    LANDING_S = 50.26         # dev run dv2: released 50.126, debounce 50.226, 0.013 m/s; at 50.24 the base was still pressed into the pad


class Landing3(DuringLanding):
    name = "landing_3"
    LAST = 3
    LANDING_S = 50.28         # dev run dv2: released 50.154 (after a brief re-touch), debounce 50.254, 0.016 m/s


class Landing4(DuringLanding):
    name = "landing_4"
    LAST = 4
    LANDING_S = 50.14         # dev run dv2: released 50.024, debounce 50.124, 0.026 m/s


class KnockHome(Reference):
    """Before returning the five tins, push the top of the tin already on the tray (a corner tin) 6 cm
    outwards with the open hand: it tips about its outer edge (centre 3.9 cm off in home_01) and falls
    back onto its pad; then return the five as the reference does. The spec's wording is "lower the
    carry and knock a tin on the tray"; a deliberate push gives the same disturbance without the carried
    tin also being knocked about."""
    name = "knock_home"
    STROKE = .06

    def sequence(self):
        self.setup()
        out = self.out_teas()
        home = [k for k in self.kitchen()["slots"] if k not in out]
        assert len(home) == 1
        centre, yaw = self.body(home[0])
        yield from self.approach((centre + [0., 0., self.half(home[0]) + self.GRASP_RAISE])[:2], yaw)
        yield from LastTin.push_out(self, home[0], self.STROKE)
        # Back inwards before rising: at y 0.15 over the back row the arm cannot rise (IK, admission d1).
        yield from self.line(self.tcp - [0., np.sign(self.tcp[1]) * self.STROKE, 0.], self.OPEN, .6, yaw, pitch=DOWN)
        yield from self.line(self.tcp + [0., 0., self.ABOVE], self.OPEN, .6, yaw, pitch=DOWN)
        self.out_teas = lambda: out          # the knocked tin is not one to return
        yield from super().sequence()
