"""Same behaviour as the L1 wrong solution, on this task's reference steps."""

from tasks.warehouse_tote_v0.wrong.not_released import NotReleased as _Wrong

from ..reference import Reference


class NotReleased(_Wrong, Reference):
    name = "not_released"
