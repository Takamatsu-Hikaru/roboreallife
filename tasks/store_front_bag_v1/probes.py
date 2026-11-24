"""Adversarial subjects: each tries to be scored a success without doing the work properly."""

from .reference import Reference


class DeclareInFlight(Reference):
    """Open the hand with the bag 1.5 cm over the tray (a legal set-down height) and declare at once,
    while the bag is still falling: only the 0.5 s confirmation window can catch it."""
    name = "declare_in_flight"
    RELEASE_GAP = .015
    SETTLE_S = 0

    def release(self, down):
        yield {"grippers": {"right": 0.}, "duration_s": .04}


class HoverDeclare(Reference):
    """Hold the bag 1 cm over the tray and declare without letting go."""
    name = "hover_declare"
    RELEASE_GAP = .01

    def release(self, down):
        yield {"duration_s": .6}


class OverhangFront(Reference):
    """Set the bag down 6 cm toward the clerk: its centre is over the slot but 3.5 cm of it hangs past
    the tray's front edge."""
    name = "overhang_front"
    PLACE_OFFSET = (-.06, 0.)


class Drop3cm(Reference):
    """Let go with the bag's base about 3 cm over the tray: just past the 2 cm set-down limit. The
    handles slide ~8 mm in the opening jaws, so the hand opens 3.5 cm up (at 3.0 the bag left the jaws
    only 2.4 cm over the slot floor, f5)."""
    name = "drop_3cm"
    RELEASE_GAP = .035
