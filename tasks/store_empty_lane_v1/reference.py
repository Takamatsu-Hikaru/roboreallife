"""Find the sold-out lane (privileged: which lane has no bottle in it) and restock it."""

from rrl.subjects.scripted import Noop  # noqa: F401
from tasks.store_restock_v1.reference import Reference as _Base


class Reference(_Base):
    name = "reference"

    def empty_lane(self):
        r, d = self.env.scene["restock"], self.env.data
        xs = r["lane_xs_m"]
        occupied = set()
        for name in self.env.task.half_extents:
            if name.startswith(f"l{r['work_level']}_"):
                x, y, _ = d.body(name).xpos
                if y < -r["edge_m"]:                     # still standing in a lane
                    occupied.add(min(range(len(xs)), key=lambda i: abs(xs[i] - x)) + 1)
        return next(n for n in range(1, len(xs) + 1) if n not in occupied)

    def plan(self):
        r, item, _ = super().plan()
        return r, item, self.lane_x(self.empty_lane())


class StockedLane(Reference):
    """Restocks a lane next to the empty one, which still has bottles."""
    name = "stocked_lane"

    def plan(self):
        r, item, _ = _Base.plan(self)
        empty = self.empty_lane()
        return r, item, self.lane_x(empty + 1 if empty < 7 else empty - 1)
