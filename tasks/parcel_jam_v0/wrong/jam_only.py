"""Clear the exception parcel into the tray, then declare done: the 4417 carton is never inducted."""

from ..reference import Reference


class JamOnly(Reference):
    name = "jam_only"

    def sequence(self):
        self.r = self.env.scene["induct"]
        yield from self.clear_jam()
        yield {"done": True}
