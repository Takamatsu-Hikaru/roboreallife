"""L1 wrong solution on this task's reference."""

from tasks.pharmacy_pick_v0.wrong import on_rim as l1

from ..reference import Reference


class OnRim(l1.OnRim, Reference):
    name = "on_rim"

    def destination(self):
        d = self.env.data
        tcp = d.body(self.env.robot["arms"]["right"]["tcp"]).xpos
        ahead = d.body(self.item).xpos[0] - tcp[0] + .010     # 0 when the carton sits as in L1
        return super().destination() - [ahead + .004, 0., 0.]
