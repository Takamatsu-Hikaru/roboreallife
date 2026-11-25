"""Carry the exception parcel over the tray and hold it there, its base 3 cm over the tray's rim, then
declare done: it hangs over the tray but is neither in it nor resting on its floor (review C7: "hovering
over the tray")."""

from ..reference import Reference


class JamHover(Reference):
    name = "jam_hover"
    OVER_RIM = .03

    def sequence(self):
        self.r = self.env.scene["induct"]
        yield from self.grab_jam()
        yield from self.carry_jam()
        yield {"duration_s": .3}
        base = float(self.env.data.body(self.r["jam"]).xpos[2] - self.jam_half[2])
        hover = self.tcp - [0., 0., base - (self.r["tray_wall_top_m"] + self.OVER_RIM)]
        yield from self.line(hover, self.JAM_CLOSURE, .8, 0.)
        yield {"duration_s": .4}
        yield {"done": True}
