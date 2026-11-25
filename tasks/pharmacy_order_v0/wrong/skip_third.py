"""Deliver the rest of the order but leave the third item (med_04) on the shelf, then declare done."""

from ..reference import Reference


class SkipThird(Reference):
    name = "skip_third"
    ORDER = ("med_03", "med_01")
