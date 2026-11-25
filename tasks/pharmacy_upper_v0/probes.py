"""L1 adversarial subjects on this task's reference."""

from tasks.pharmacy_pick_v0 import probes as l1

from .reference import Reference


class TossFromOutside(l1.TossFromOutside, Reference):
    name = "toss_from_outside"


class ClampInside(l1.ClampInside, Reference):
    name = "clamp_inside"


class DeclareInFlight(l1.DeclareInFlight, Reference):
    name = "declare_in_flight"


class DragBasket(l1.DragBasket, Reference):
    name = "drag_basket"

    def release(self, destination):
        # As L1, except the last move: straight up off the rim, not up and sideways.
        yield self.move(destination, 0., 0, .20)
        point = self.env.data.body(self.item).xpos.copy() + [.035, -.060, 0.]
        point[2] = .605
        yield self.move(point, 0., 0, .28)
        yield self.move(point, 0., 0, .56)
        yield self.move(point + [0., 0., .16], 0., 0, .5)


class LateRelease(l1.LateRelease, Reference):
    name = "late_release"
    OPEN_AT = 119.58
