"""Same motions as store_restock_v1; the task differs in what is on the stock shelf (lookalikes)."""

from rrl.subjects.scripted import Noop  # noqa: F401
from tasks.store_restock_v1.reference import Reference as _Base


class Reference(_Base):
    name = "reference"


class Lookalike(_Base):
    """Takes the 无糖 lookalike instead of the requested 微糖 bottle."""
    name = "lookalike"
    item = "stock_03"


class LookalikeLane(_Base):
    """The right bottle into lane 3, which holds the lookalike product, next to lane 4."""
    name = "lookalike_lane"
    lane = 3
