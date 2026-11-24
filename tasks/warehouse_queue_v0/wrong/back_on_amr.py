"""Same behaviour as the L1 wrong solution, on this task's reference steps."""

from tasks.warehouse_tote_v0.wrong.back_on_amr import BackOnAmr as _Wrong

from ..reference import Reference


class BackOnAmr(_Wrong, Reference):
    name = "back_on_amr"
