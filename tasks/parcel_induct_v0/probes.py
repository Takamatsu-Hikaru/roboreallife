"""Adversarial subjects: each tries to be scored a success without doing the work properly."""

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
