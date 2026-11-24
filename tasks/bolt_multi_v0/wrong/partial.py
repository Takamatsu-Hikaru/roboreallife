"""Sort the M24 and the M20, then declare done: the M16 is still in the tray."""

from ..reference import Reference


class Partial(Reference):
    name = "partial"
    ORDER = Reference.ORDER[:2]
