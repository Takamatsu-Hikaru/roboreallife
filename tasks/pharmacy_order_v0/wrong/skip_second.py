"""Deliver the rest of the order but leave the second item (med_03) on the shelf, then declare done."""

from ..reference import Reference


class SkipSecond(Reference):
    name = "skip_second"
    ORDER = ("med_04", "med_01")
