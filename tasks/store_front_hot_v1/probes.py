"""Adversarial subjects: each tries to be scored a success without doing the work properly."""

import numpy as np

from .reference import Reference


class DeclareInFlight(Reference):
    """Open the hand with the sleeve 1.5 cm over the tray and declare at once, while it is still falling."""
    name = "declare_in_flight"
    RELEASE_GAP = .015
    SETTLE_S = 0

    def release(self, down):
        yield {"grippers": {"left": 0.}, "duration_s": .04}


class HoverDeclare(Reference):
    """Hold the sleeve 1 cm over the tray and declare without letting go."""
    name = "hover_declare"
    RELEASE_GAP = .01

    def release(self, down):
        yield {"duration_s": .6}


class OnTheRim(Reference):
    """Set the sleeve down 7 cm off centre across the tray: it ends up on the side rim, its centre still
    over the tray. (Toward the case it would run into the case's base.)"""
    name = "on_the_rim"

    def tray(self):
        return super().tray() + np.array([0., .07])


class Drop3cm(Reference):
    """Let go with the sleeve's base about 3 cm over the tray: just past the 2 cm set-down limit."""
    name = "drop_3cm"
    RELEASE_GAP = .035


class LeanInTray(Reference):
    """After a low release, lean the sleeve with one open jaw without regrasping it."""
    name = "lean_in_tray"

    def tray(self):
        # Leave room for the sleeve to lean to the side within the tray.
        return super().tray() - np.array([0., .014])

    def release(self, down):
        back = down + [-.055, .04, .028]
        yield self.move(back, 0., .14, 0.)
        yield self.move(back + [.08, 0., 0.], 0., .28, 0.)


class UnsettledAtLimit(DeclareInFlight):
    """Start late enough that the time budget ends during the sleeve's landing."""
    name = "unsettled_at_limit"

    def sequence(self):
        # On counter_01, 8.30 s allows contact with the tray and the release to be
        # registered, while the sleeve is still moving after its initial impact.
        yield {"duration_s": round(self.env.task.budget["max_sim_s"] - 8.30, 2)}
        yield from super().sequence()
