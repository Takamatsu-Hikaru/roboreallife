"""L1 wrong solution on this task's reference."""

from tasks.pharmacy_pick_v0.wrong import sweep_neighbor as l1

from ..reference import Reference


class SweepNeighbor(l1.SweepNeighbor, Reference):
    name = "sweep_neighbor"
