"""Legal variations of the reference: each changes one permitted aspect of the motion."""

from .reference import Reference


class OffsetPlace(Reference):
    """Set the last tin (tea_0) down 1 cm off its pad centre along Y, towards the tray's side edge where
    there is one (the pad region leaves 1.7 cm of slack along Y)."""
    name = "offset_place"

    def order(self, out):
        order = self.default_order(out)
        y = self.kitchen()["slots"][order[-1]][1]
        self.PLACE_OFFSET_LAST = (0., -.01 if y < 0 else .01)
        return order


class SlowApproach(Reference):
    """Take 4.2 s instead of 3.0 s for the first reach."""
    name = "slow_approach"
    FIRST_S = 4.2
