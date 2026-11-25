"""Adversarial subjects for the blocked task. The L1 tricks act on the target delivery (the blocker is
then left aside); declare_on_restore declares the instant the blocker is let go back in its place."""

from tasks.pharmacy_pick_v0 import probes as l1

from .reference import Reference


class TossFromOutside(Reference):
    """The blocker is put back afterwards, so the toss is the only thing wrong."""
    name = "toss_from_outside"

    def deliver(self):
        yield from l1.TossFromOutside.deliver(self)


class ClampInside(Reference):
    name = "clamp_inside"
    RESTORE = False

    def release(self, destination):
        yield from l1.ClampInside.release(self, destination)


class DragBasket(Reference):
    name = "drag_basket"
    RESTORE = False

    def release(self, destination):
        yield from l1.DragBasket.release(self, destination)


class DeclareOnRestore(Reference):
    """Everything right, but done is declared the moment the blocker leaves the fingers."""
    name = "declare_on_restore"
    SETTLE_S = 0

    def shelve(self, centre, yaw, back=True):
        self.shelved = getattr(self, "shelved", 0) + 1
        for action in super().shelve(centre, yaw, back):
            if self.shelved == 2 and (action.get("grippers") or {}).get("right") == 0:
                # The opening command for one control tick, then declare while the fingers let go.
                yield dict(action, duration_s=self.env.scene["control_period_s"])
                yield {"done": True}
                return
            yield action
