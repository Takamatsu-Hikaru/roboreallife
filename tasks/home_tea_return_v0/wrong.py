"""Wrong solutions (lead/tasks/H1-household-spec.md sections 4 and 6b). Each changes the reference only
through the TeaTray hooks of scenes/home_kitchen_v1/policy.py; all of them act on tea_0, the bound target
(the out tin first in pad order). The reference already places tea_0 last (front row last, and within a
row +Y first); the explicit orders below keep it so."""

import numpy as np

from .reference import Reference


class Bound(Reference):
    """The reference plus this state's bindings: tea_0..2 are the out tins in pad order."""

    def bound(self, out):
        keys = list(self.kitchen()["slots"])
        return sorted(out, key=keys.index)

    def target_last(self, out):
        """Default order with tea_0 moved to the end."""
        first = self.bound(out)[0]
        return [k for k in self.default_order(out) if k != first] + [first]


class Swapped(Bound):
    """All three neatly placed, but tea_0 and tea_1 on each other's pads."""
    name = "swapped"

    def order(self, out):
        t = self.bound(out)
        self.SLOT_OF = {t[0]: t[1], t[1]: t[0]}
        return self.default_order(out)


class ByPosition(Bound):
    """Never reads a label: takes the tins in counter-spot order (SPOTS index) and puts them on the empty
    pads in pad order. The state table makes this misplace tea_0 in every state.

    It also picks in spot order (near counter row first). In pad order the hand came down on a tin in the
    far counter row with another tin still standing 7.5 cm in front of it, toppled it and lost the grasp
    twice (L2 home_03, run l2a); the reference's order never meets that layout."""
    name = "by_position"

    def order(self, out):
        spots = [np.asarray(s) for s in self.kitchen()["spots"]]

        def spot(key):
            xy = self.env.data.body(key).xpos[:2]
            return min(range(len(spots)), key=lambda i: np.hypot(*(spots[i] - xy)))

        by_spot = sorted(out, key=spot)
        self.SLOT_OF = dict(zip(by_spot, self.bound(out)))
        return by_spot


class Partial(Bound):
    """Places tea_0 and tea_1, then declares done with tea_2 still on the counter."""
    name = "partial"

    def order(self, out):
        skip = self.bound(out)[2]
        return [k for k in self.default_order(out) if k != skip]


class NotReleased(Bound):
    """Places all three, tea_0 last, and finishes with the jaws still closed on tea_0."""
    name = "not_released"
    HOLD_LAST = True

    def order(self, out):
        return self.target_last(out)


class DropHigh(Bound):
    """Places all three, tea_0 last, and lets go of tea_0 6 cm over its pad."""
    name = "drop_high"
    RELEASE_GAP_LAST = .06

    def order(self, out):
        return self.target_last(out)


class DeclareEarly(Bound):
    """Declares done after placing one tin that is not tea_0."""
    name = "declare_early"
    STOP_AFTER = 1

    def order(self, out):
        return self.target_last(out)
