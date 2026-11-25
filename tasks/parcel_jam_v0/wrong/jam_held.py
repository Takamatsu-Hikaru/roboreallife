"""Put the exception parcel into the tray as the reference, then close the fingers on it again where it lies
on the tray floor, keep holding it and declare done (review C7: "still gripping the exception parcel").
The 4417 carton is never taken: with one hand it cannot be inducted while the other parcel is held.
(p1a1: lowering the held parcel onto the floor did not work, the hand stopped 1.6 cm short over the tray's
near wall; taking it again where it lies does.)"""

from ..reference import Reference


class JamHeld(Reference):
    name = "jam_held"

    def sequence(self):
        self.r = self.env.scene["induct"]
        yield from self.clear_jam()
        yield from self.regrasp_jam()
        yield {"duration_s": .4}
        yield {"done": True}
