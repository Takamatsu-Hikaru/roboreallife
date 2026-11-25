"""Clear the exception parcel, lower the 4417 carton into the frame and stop with the fingers closed."""

from ..reference import Reference


class NotReleased(Reference):
    name = "not_released"

    def release(self, down):
        yield self.move(down, self.closure, .6, self.yaw)
