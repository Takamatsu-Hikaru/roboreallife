"""Induct the label-down carton as in L1, without turning it over: it lands in the frame label-down."""

from tasks.parcel_induct_v0.reference import Reference


class NoFlip(Reference):
    name = "no_flip"
    item = "parcel_01"
