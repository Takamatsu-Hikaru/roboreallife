"""Sort the M20x80 bolt into the M20x60 bin: the thread matches, the length was not checked."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    item = "bolt_m20x80"
