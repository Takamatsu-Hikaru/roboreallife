"""Take the M16 standing beside the M20 (front row) and put it into the M20 bin: the stray was not
recognised."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    item = "bolt_m16_a"
