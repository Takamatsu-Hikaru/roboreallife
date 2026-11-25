"""The L1 legal variations. The landing spot and the turn change only the last box (the target, which
the variant metrics follow): applied to every box, the shifted first box landed against the second
(admitlite w1 shelf_01) and the turned hand was out of reach over the near end of the basket (q1
admission: the controller rejected it)."""

from tasks.pharmacy_pick_v0 import variants as l1

from .reference import Reference


class OffsetLanding(Reference):
    name = "offset_landing"
    SHIFT = -.03            # m across the basket (along x the carton tipped against the far wall: w3)

    def destination(self):
        d = super().destination()
        return d + [0., self.SHIFT, 0.] if self.item == self.env.task.target else d


class TurnBeforeRelease(Reference):
    name = "turn_before_release"
    TURN = .40              # rad about the vertical

    def release(self, destination):
        if self.item != self.env.task.target:
            yield from super().release(destination)
            return
        yield self.move(destination, self.TURN, self.closure, .50)
        yield self.move(destination, self.TURN, 0, .20)
        # Straight up, not back and up as in L1: there the turned hand knocked the box next to it (w4).
        yield self.move(destination + [0., 0., .15], self.TURN, 0, .50)


class SlowApproach(l1.SlowApproach, Reference):
    name = "slow_approach"
