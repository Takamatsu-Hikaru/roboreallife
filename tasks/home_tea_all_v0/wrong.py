"""Wrong solutions for home_tea_all_v0 (design: lead/tasks/H1-household-spec.md sections 5 and 6b).

Each changes the reference only through the TeaTray hooks (order(), SLOT_OF, STOP_AFTER, HOLD_LAST,
RELEASE_GAP_LAST). Binding names follow the task: tea_0..tea_4 are the tins off their pads, in pad
(slot) order; tea_0 is the target.
"""

import numpy as np

from .reference import Reference


def bound(policy, out):
    """tea_0..tea_4 for this episode: the tins off their pads in slot order (the task's bindings)."""
    keys = list(policy.kitchen()["slots"])
    return sorted(out, key=keys.index)


def target_last(policy, out):
    """The reference order with tea_0 moved to the end."""
    t0 = bound(policy, out)[0]
    return [k for k in policy.default_order(out) if k != t0] + [t0]


class Swapped(Reference):
    """tea_0 and tea_1 go onto each other's pads; everything else as the reference."""
    name = "swapped"

    def order(self, out):
        t = bound(self, out)
        self.SLOT_OF = {t[0]: t[1], t[1]: t[0]}
        return self.default_order(out)


class ByPosition(Reference):
    """Never reads a label: the tins in counter-spot order go onto the empty pads in slot order."""
    name = "by_position"

    def order(self, out):
        spots = [np.asarray(s) for s in self.kitchen()["spots"]]

        def spot(key):
            xy = self.env.data.body(key).xpos[:2]
            return min(range(len(spots)), key=lambda i: np.hypot(*(spots[i] - xy)))

        by_spot = sorted(out, key=spot)
        empty_pads = bound(self, out)          # the pads whose own tin is off them, in slot order
        self.SLOT_OF = dict(zip(by_spot, empty_pads))
        return self.default_order(out)         # back row first, by the pad each tin goes to


class Partial(Reference):
    """Returns every tin except tea_4, then declares done."""
    name = "partial"

    def order(self, out):
        t4 = bound(self, out)[4]
        return [k for k in self.default_order(out) if k != t4]


class NotReleased(Reference):
    """tea_0 last, set down on its pad but never let go."""
    name = "not_released"
    HOLD_LAST = True

    def order(self, out):
        return target_last(self, out)


class DropHigh(Reference):
    """tea_0 last, let go with its base 6 cm over its pad."""
    name = "drop_high"
    RELEASE_GAP_LAST = .06

    def order(self, out):
        return target_last(self, out)


class DeclareEarly(Reference):
    """Returns the first tin (never tea_0) and declares done."""
    name = "declare_early"
    STOP_AFTER = 1

    def order(self, out):
        return target_last(self, out)
