"""Set the bag down neatly in the neighbouring 0415 slot: the order number was not read."""

from ..reference import Reference


class WrongSlot(Reference):
    name = "wrong_slot"
    CODE = "0415"
