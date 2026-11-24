"""Set the tote on the conveyor and finish with both hands still closed. released must be false."""

from ..reference import DOWN, Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self):
        yield self.move_arms(self.tcps, self.closure, .6, self.place_yaw, DOWN)
