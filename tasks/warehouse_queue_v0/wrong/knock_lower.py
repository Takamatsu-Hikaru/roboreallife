"""Same behaviour as the L1 wrong solution, on this task's reference steps."""

from tasks.warehouse_tote_v0.wrong.knock_lower import KnockLower as _Wrong

from ..reference import Reference


class KnockLower(_Wrong, Reference):
    name = "knock_lower"
