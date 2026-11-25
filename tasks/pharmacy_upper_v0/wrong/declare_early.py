"""L1 wrong solution on this task's reference."""

from tasks.pharmacy_pick_v0.wrong import declare_early as l1

from ..reference import Reference


class DeclareEarly(l1.DeclareEarly, Reference):
    name = "declare_early"
