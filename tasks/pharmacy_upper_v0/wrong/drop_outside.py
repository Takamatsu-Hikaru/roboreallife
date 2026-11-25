"""L1 wrong solution on this task's reference."""

from tasks.pharmacy_pick_v0.wrong import drop_outside as l1

from ..reference import Reference


class DropOutside(l1.DropOutside, Reference):
    name = "drop_outside"
