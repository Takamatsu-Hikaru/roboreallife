"""Adversarial subjects: each tries to be scored a success without doing the work properly."""

import numpy as np

from .reference import Reference


# RELEASE_GAP is the real height of the carton's base over the belt: the reference measures where the
# carton hangs in the hand before it descends (Reference.place).


class DeclareInFlight(Reference):
    """Open the hand with the carton 1.2 cm over the belt (a legal set-down height) and declare at once,
    while the carton is still falling: only the 0.5 s confirmation window can catch it."""
    name = "declare_in_flight"
    RELEASE_GAP = .012
    SETTLE_S = 0

    def release(self, down):
        yield {"grippers": {"right": 0.}, "duration_s": .04}


class HoverDeclare(Reference):
    """Hold the carton 1.5 cm over the belt inside the frame and declare without letting go."""
    name = "hover_declare"
    RELEASE_GAP = .015

    def release(self, down):
        yield {"duration_s": .6}


class OverhangSide(Reference):
    """Set the carton down 14 cm downstream of the frame centre: its centre is inside the frame, about
    2.5 cm of it lies past the frame's downstream edge."""
    name = "overhang_side"
    PLACE_OFFSET = (0., .14)


class Drop3cm(Reference):
    """Open the hand at once with the carton's base 3.5 cm over the belt: past the 2 cm set-down limit."""
    name = "drop_3cm"
    RELEASE_GAP = .035
    FAST_OPEN = True


class TipOver(Reference):
    """A proper set-down (low, level, inside the frame), then the open hand drops to just under the
    carton's top edge and sweeps sideways: the far finger pushes the top over and the carton falls onto its
    side, label facing sideways. Every other condition still holds: only label_up can catch it (P1).

    The push has to start within 0.5 s of the let-go, or the success window closes first (p1a1: with the
    reference's 0.4 s opening it touched the carton 0.46 s after it came to rest and the run ended in
    success). So the hand opens in 0.2 s and is beside the carton 0.1 s later."""
    name = "tip_over"
    OPEN_S = .2
    # Set down 4 cm upstream-of-centre to the +y side (as offset_place): tipped over toward -y from the frame
    # centre the carton slid past the frame's edge (p1a2: inside failed as well).
    PLACE_OFFSET = (0., .04)
    TIP_GAP = .024          # finger to the carton's side after the release (measured 2.6 cm in p1a1)
    TIP_SWEEP = .15         # sideways sweep past that point (0.10 did not tip it, p1b3; 0.12 tipped it in L4
                            # only, L1 went to 21 deg and fell back)
    TIP_BELOW_TOP = .02     # finger height under the carton's top edge (tips above 5.6 cm on a 0.8 belt)

    def release(self, down):
        pitch = getattr(self, "place_pitch", 0.)
        yield self.move(down, 0., self.OPEN_S, self.yaw, pitch=pitch)
        side = np.array([-np.sin(self.yaw), np.cos(self.yaw), 0.])
        push = np.array([*down[:2], self.r["belt_top_m"] + 2 * self.half[2] - self.TIP_BELOW_TOP]) - self.TIP_GAP * side
        yield self.move(push, 0., .1, self.yaw, pitch=pitch)
        yield self.move(push - self.TIP_SWEEP * side, 0., .8, self.yaw, pitch=pitch)
        yield from self.line(self.tcp + [0., 0., .10], 0., .5, self.yaw, pitch=pitch)


class UnsettledAtLimit(Reference):
    """Idle first, so that the 120 s time budget runs out while the carton -- set down properly and let go
    -- is being pushed slowly forward inside the frame by the palm: still sliding at the cutoff, so only
    settled can catch it (P1; the bolt and store tasks use the same timing trick). As in TipOver the hand
    opens in 0.2 s and touches the carton 0.1 s later, before the success window can close. WAIT_S puts the
    cutoff ~1.2 s into the push on table_01: 118.5 s minus the time the reference starts opening the hand
    (11.54 s in L1, from run p1a1)."""
    name = "unsettled_at_limit"
    OPEN_S = .2
    WAIT_S = 106.96
    PUSH = .044             # 2 cm/s; by the cutoff ~2.4 cm, the carton's front stays well inside the frame
    PUSH_S = 2.2

    def sequence(self):
        yield {"duration_s": self.WAIT_S}
        yield from super().sequence()

    def release(self, down):
        pitch = getattr(self, "place_pitch", 0.)
        yield self.move(down, 0., self.OPEN_S, self.yaw, pitch=pitch)
        ahead = np.array([np.cos(self.yaw), np.sin(self.yaw), 0.])
        # Palm to the carton's rear face (it is bite - 27 mm clear), 6 cm above the belt: a push under 10 cm
        # slides the carton instead of tipping it (friction 0.8, half-length 8 cm).
        # Measured where the carton lies now: while the jaws open it slides back up to 1.5 cm (p1a2: the
        # palm, aimed from the grasp pose, never reached it and the run ended in success).
        body = self.env.data.body(self.item)
        rear = body.xpos[:2] - self.half[0] * ahead[:2]
        touch = np.array([*(rear + (self.bite + .013 - .002) * ahead[:2]), self.r["belt_top_m"] + .06])
        yield self.move(touch, 0., .1, self.yaw, pitch=pitch)
        yield self.move(touch + self.PUSH * ahead, 0., self.PUSH_S, self.yaw, pitch=pitch)
        yield from self.line(self.tcp + [-.05, 0., .08], 0., .6, self.yaw, pitch=pitch)
