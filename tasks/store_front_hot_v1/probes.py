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
