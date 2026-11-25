"""Induct the other carton, the one already lying label-up (as in L1), and leave the label-down one."""

from tasks.parcel_induct_v0.reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    item = "parcel_02"
