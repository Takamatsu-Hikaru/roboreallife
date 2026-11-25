"""L1 wrong solution on this task's reference."""

from tasks.pharmacy_pick_v0.wrong import not_released as l1

from ..reference import Reference


class NotReleased(l1.NotReleased, Reference):
    name = "not_released"
