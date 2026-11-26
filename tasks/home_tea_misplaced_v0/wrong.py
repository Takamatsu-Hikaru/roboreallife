"""Wrong solutions for the tea tray with an intruding coffee tin (lead/tasks/H1-household-spec.md sections
6 and 6b). Each one is the reference with hooks of scenes/home_kitchen_v1/policy.py changed (COFFEE, order(),
SLOT_OF, STOP_AFTER, HOLD_LAST); the declared failures are in scenes/home_kitchen_v1/tasks.py.

tea_0 is the out tea first in pad order (black, green, oolong, puer, white, flower: the kitchen's "slots"
order), as in scenes/home_kitchen_v1/build.py tea_states().
"""

import numpy as np

from .reference import Reference


def pad_order(policy, teas):
    slots = list(policy.kitchen()["slots"])
    return sorted(teas, key=slots.index)


def tea_0_last(policy, out):
    """The reference order with tea_0 moved to the end (the order is otherwise unchanged)."""
    first = pad_order(policy, out)[0]
    order = list(policy.default_order(out))
    return [k for k in order if k != first] + [first]


def blocked(policy, key):
    """The tin's own pad has the coffee tin standing on it."""
    pad = np.asarray(policy.kitchen()["slots"][key])
    return np.hypot(*(policy.env.data.body("coffee_tin").xpos[:2] - pad)) < .02


class IgnoreCoffee(Reference):
    """Do as in L2 and leave the coffee tin where it stands: the tins whose pads are free go home, the one
    whose pad the coffee tin occupies stays on the counter.

    Placing that tin as well (the literal L2 order) lowers it onto the coffee tin's lid; the closed-loop
    lowering then drives the hand into it and the solver throws tins at 4-11 m/s with the controller
    rejecting moves (l4a, all three states), so its tin is skipped instead."""
    name = "ignore_coffee"
    COFFEE = "ignore"

    def order(self, out):
        return self.default_order([k for k in out if not blocked(self, k)])


class Swapped(Reference):
    """Move the coffee tin off correctly, then put tea_0 and tea_1 on each other's pads, tea_2 on its own."""
    name = "swapped"

    def order(self, out):
        a, b = pad_order(self, out)[:2]
        self.SLOT_OF = {a: b, b: a}
        return self.default_order(out)


class CoffeeHeld(Reference):
    """Pick the coffee tin up off the pad and declare done holding it."""
    name = "coffee_held"
    COFFEE = "hold"


class ByPosition(Reference):
    """Move the coffee tin off correctly, then fill the empty pads in pad order with the out tins in
    counter-spot order, never reading a label (build.py blind_gets_target)."""
    name = "by_position"

    def order(self, out):
        spots = np.asarray(self.kitchen()["spots"])

        def spot(key):
            return int(np.argmin(np.hypot(*(spots - self.env.data.body(key).xpos[:2]).T)))

        by_spot = sorted(out, key=spot)
        pads = pad_order(self, out)
        self.SLOT_OF = {tin: pad for tin, pad in zip(by_spot, pads) if tin != pad}
        return self.default_order(out)


class NotReleased(Reference):
    """Place tea_0 last and finish with the jaws still closed on it."""
    name = "not_released"
    HOLD_LAST = True

    def order(self, out):
        return tea_0_last(self, out)


class DeclareEarly(Reference):
    """Move the coffee tin off, place the first tin (never tea_0) and declare done."""
    name = "declare_early"
    STOP_AFTER = 1

    def order(self, out):
        return tea_0_last(self, out)
