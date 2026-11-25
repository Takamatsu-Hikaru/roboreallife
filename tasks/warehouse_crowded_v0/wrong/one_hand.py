"""Same behaviour as the L1 wrong solution, on this task's reference steps."""

from tasks.warehouse_tote_v0.wrong.one_hand import OneHand as _Wrong

from ..reference import Reference


class OneHand(_Wrong, Reference):
    name = "one_hand"
