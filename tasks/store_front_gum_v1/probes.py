"""Adversarial subjects: each tries to be scored a success without doing the work properly. All act on
the last bottle (mint, the task's target)."""

from .reference import DOWN, Reference


class DeclareInFlight(Reference):
    """Open the hand with the mint bottle 1.5 cm over the rack and declare at once, while it falls."""
    name = "declare_in_flight"
    RELEASE_GAP = .015
    SETTLE_S = 0

    def release(self, down, last):
        if last:
            yield {"grippers": {"right": self.OPEN}, "duration_s": .04}
            yield {"done": True}
        else:
            yield from super().release(down, last)


class HoverDeclare(Reference):
    """Hold the mint bottle 1 cm over its slot and declare without letting go."""
    name = "hover_declare"
    RELEASE_GAP = .01

    def release(self, down, last):
        if last:
            yield self.move(down, self.closure, .6, 0., pitch=DOWN)
        else:
            yield from super().release(down, last)


class OverhangBack(Reference):
    """Set the mint bottle down 5 cm deep in its slot: its centre is still on the rack but a third of
    its base hangs past the back edge."""
    name = "overhang_back"
    PLACE_OFFSET = (.05, 0.)


class Drop3cm(Reference):
    """Let go of the mint bottle with its base about 3 cm over the rack: past the 2 cm set-down limit."""
    name = "drop_3cm"
    RELEASE_GAP = .035
