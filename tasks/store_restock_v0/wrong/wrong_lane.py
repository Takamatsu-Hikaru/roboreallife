"""Put the right bottle into lane 2, next to the requested lane 3."""

from ..reference import Reference


class WrongLane(Reference):
    name = "wrong_lane"
    lane = 2
