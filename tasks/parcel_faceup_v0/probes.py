"""Adversarial subjects (the L1 ones, on this task's reference: after the flip, hand upside down)."""

import numpy as np

from tasks.parcel_induct_v0 import probes as l1

from .reference import Reference


class DeclareInFlight(l1.DeclareInFlight, Reference):
    name = "declare_in_flight"


class HoverDeclare(l1.HoverDeclare, Reference):
    name = "hover_declare"


class OverhangSide(l1.OverhangSide, Reference):
    name = "overhang_side"


class Drop3cm(l1.Drop3cm, Reference):
    name = "drop_3cm"
    RELEASE_GAP = .045      # the upside-down carton slides down the opening fingers before it drops


class UnsettledAtLimit(l1.UnsettledAtLimit, Reference):
    """As L1, but the push goes sideways with the near finger, low: upside down, the wrist camera hangs
    17-20 cm behind the TCP just short of the belt's side rail, so the hand cannot move forward, and the
    hand sits too high on the carton to push it without tipping it over."""
    name = "unsettled_at_limit"
    WAIT_S = 99.74          # 118.5 s minus 18.76 s (the reference starts opening the hand, p1a1 table_01)
    PUSH = .044
    PUSH_S = 2.2

    def release(self, down):
        pitch = getattr(self, "place_pitch", 0.)
        yield self.move(down, 0., self.OPEN_S, self.yaw, pitch=pitch)
        side = np.array([-np.sin(self.yaw), np.cos(self.yaw), 0.])
        # Finger 3.5 cm over the belt (below the 5.6 cm tipping height), 2 mm short of the carton's side where
        # it lies now (the inner face of the finger sat 6.5 cm from the TCP in L1, p1a1).
        centre = self.env.data.body(self.item).xpos[:2]
        touch = np.array([*(centre + (self.half[1] + .002 - .065) * side[:2]), self.r["belt_top_m"] + .035])
        yield self.move(touch, 0., .12, self.yaw, pitch=pitch)
        yield self.move(touch - self.PUSH * side, 0., self.PUSH_S, self.yaw, pitch=pitch)
        yield from self.line(self.tcp + [0., 0., .08], 0., .6, self.yaw, pitch=pitch)
