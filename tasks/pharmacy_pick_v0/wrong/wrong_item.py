"""Place the 0.50 g lookalike in the basket. The target remains outside."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    item = "med_02"
