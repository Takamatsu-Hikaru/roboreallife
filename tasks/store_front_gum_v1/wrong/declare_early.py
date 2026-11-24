"""Declare done after stocking the first bottle."""

from ..reference import Reference


class DeclareEarly(Reference):
    name = "declare_early"
    STOP_AFTER = 1
