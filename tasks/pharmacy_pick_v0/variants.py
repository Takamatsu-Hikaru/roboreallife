"""Change one permitted aspect of the reference motion for each paired run."""

from .reference import Reference


class OffsetLanding(Reference):
    name = "offset_landing"

    def destination(self):
        return super().destination() + [.055, 0., 0.]


class TurnBeforeRelease(Reference):
    name = "turn_before_release"

    def release(self, destination):
        yield self.move(destination, .40, self.closure, .50)
        yield self.move(destination, .40, 0, .20)
        yield self.move(destination + [-.06, 0., .045], .40, 0, .34)


class SlowApproach(Reference):
    name = "slow_approach"

    def move(self, xyz, yaw, grip, duration, roll=0.):
        if grip == 0 and duration == 1.2:
            duration = 1.8
        return super().move(xyz, yaw, grip, duration, roll)
