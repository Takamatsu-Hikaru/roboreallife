"""Restock the sugar-free oolong lookalike instead. The target stays on the cart."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    item = "drink_02"
