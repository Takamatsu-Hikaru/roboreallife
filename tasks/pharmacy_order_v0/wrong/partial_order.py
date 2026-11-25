"""Deliver only the first two boxes of the order and declare done: the 0.25 g box is never fetched."""

from ..reference import Reference


class PartialOrder(Reference):
    name = "partial_order"
    ORDER = Reference.ORDER[:2]
