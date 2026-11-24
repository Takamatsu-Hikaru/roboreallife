"""Legal variations (the L1 ones, applied to every bolt of the order)."""

from tasks.bolt_sort_v0 import variants as l1

from .reference import Reference


class OffsetPlace(l1.OffsetPlace, Reference):
    name = "offset_place"


class SlowApproach(l1.SlowApproach, Reference):
    name = "slow_approach"
