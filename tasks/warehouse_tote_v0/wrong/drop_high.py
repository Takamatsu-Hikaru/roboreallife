"""Carry the tote over the conveyor inlet and let go at carrying height, its base 8 cm above the
rollers: a drop, not a set-down. Only set_down should fail.

(A 0.25 m drop is out of the arms' reach over the conveyor; that version never opened the hands.)
"""

from ..reference import DOWN, Reference


class DropHigh(Reference):
    name = "drop_high"

    def place(self):
        centre, yaw = self.place_pose()
        top = centre[2] + self.half_z()
        yield self.move_arms(self.rims(centre, yaw, top + self.LIFT), self.closure, 2.0, yaw, DOWN)
        self.place_yaw = yaw
