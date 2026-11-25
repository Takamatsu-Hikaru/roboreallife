"""L3: an order of three boxes. Fetch and deliver them one after another; each lands at its own spot
along the basket's long side so they stand side by side. The box asked for by name (the task target,
med_01) comes last, so the checks that follow the target see the end of the order.

The travel moves are steered (steering.py). Unsteered, a box fetched from a far slot left the elbow in a
posture from which the next moves swung the arm through the basket (pharmacy_order p5: the basket was
dragged or a box knocked out in 10 of 20 states)."""

from tasks.pharmacy_pick_v0.reference import Reference as _Base

from .steering import SteeredPick


class Reference(SteeredPick, _Base):
    name = "reference"
    ORDER = ("med_03", "med_04", "med_01")
    # Headless trials over the 20 states: 18 pass with the shared defaults; with 4 steps back along the lane,
    # the plain midpoint as a waypoint candidate and the wrist slowed to 1 rad/s while carrying, 20.
    RETURN_STEPS = 4
    MID_VIA = True
    CARRY_RATE = 1.0
    APPROACH_STEPS = 3
    STRICT_ARM = True
    PRE_HOME = True
    HOME_TOL = .5           # headless trials: 19 of 20 at 0.5, 18 at the shared 1.0
    OFFSETS = (-.08, 0., .08)       # along the basket's long side (x)
    RELEASE_Z = .79                 # as L1. At .72 the hand caught the rim and boxes (p4: 0/20)

    def sequence(self):
        for item, dx in zip(self.ORDER, self.OFFSETS):
            self.item, self.slot_dx = item, dx
            yield from self.fetch(item)
            yield from self.deliver()
        if self.SETTLE_S:
            yield {"duration_s": self.SETTLE_S}
        yield {"done": True}

    def destination(self):
        d = super().destination() + [self.slot_dx, 0., 0.]
        # The last box (the far spot) drops from 2 cm lower: from 0.79 m it tipped over and stuck out of the
        # basket region (w2 shelf_01); 4 cm lower the wrist touched the rim (w3).
        d[2] = self.RELEASE_Z - (.02 if self.slot_dx > 0 else 0.)
        return d

    def release(self, destination):
        yield from super().release(destination)
        # Straight up before the next fetch: the joint-space move to the aisle point dragged the basket
        # once there was more to come (pharmacy_order p1, shelf_08).
        yield self.move(destination + [-.06, 0., .20], 0., 0, .5)
