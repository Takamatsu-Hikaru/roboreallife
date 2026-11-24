"""Same behaviour as the L1 wrong solution, on this task's reference steps."""

from tasks.warehouse_tote_v0.wrong.declare_early import DeclareEarly as _Wrong

from ..reference import Reference


class DeclareEarly(_Wrong, Reference):
    name = "declare_early"
