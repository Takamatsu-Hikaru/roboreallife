"""All three requested bottles from the stock shelf into lane 4, one after another."""

from rrl.subjects.scripted import Noop  # noqa: F401
from tasks.store_restock_v1.reference import Reference as _Base

BOTTLES = ["stock_02_a", "stock_02_b", "stock_02_c"]


class Reference(_Base):
    name = "reference"
    bottles = BOTTLES

    def sequence(self):
        r, _, lane_x = self.plan()
        for bottle in self.bottles:
            yield from self.fetch(bottle)
            yield from self.stow(lane_x)
        # The last bottle was still sliding when done was declared once (shelf_08, first run).
        yield {"duration_s": self.SETTLE_S}


class TwoOnly(Reference):
    """Stops after two of the three bottles."""
    name = "two_only"
    bottles = BOTTLES[:2]


class Mixed(Reference):
    """The third bottle restocked is the other product on the shelf."""
    name = "mixed"
    bottles = BOTTLES[:2] + ["stock_10"]
