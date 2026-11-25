"""L1 wrong solution on this task's reference."""

from tasks.pharmacy_pick_v0.wrong import wrong_item as l1

from ..reference import Reference


class WrongItem(l1.WrongItem, Reference):
    name = "wrong_item"
