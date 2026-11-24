"""Swap the M20 and M24 bins (labels misread); the M16 goes to its own bin."""

from ..reference import Reference


class Swapped(Reference):
    name = "swapped"
    BINS = {"bolt_m16": "bin_m16", "bolt_m20": "bin_m24", "bolt_m24": "bin_m20"}
