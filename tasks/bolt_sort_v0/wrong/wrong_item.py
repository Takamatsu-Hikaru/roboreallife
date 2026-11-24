"""Sort the M24 bolt into the M20 bin instead of the M20 bolt."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    item = "bolt_m24"
