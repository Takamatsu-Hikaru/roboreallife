"""Same behaviour as the L1 wrong solution, on this task's reference steps."""

from tasks.warehouse_tote_v0.wrong.drop_high import DropHigh as _Wrong

from ..reference import Reference


class DropHigh(_Wrong, Reference):
    name = "drop_high"
