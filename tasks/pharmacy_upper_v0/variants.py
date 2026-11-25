"""L1 legal variations on this task's reference."""

from tasks.pharmacy_pick_v0 import variants as l1

from .reference import Reference


class OffsetLanding(l1.OffsetLanding, Reference):
    name = "offset_landing"


class TurnBeforeRelease(l1.TurnBeforeRelease, Reference):
    name = "turn_before_release"


class SlowApproach(l1.SlowApproach, Reference):
    name = "slow_approach"
