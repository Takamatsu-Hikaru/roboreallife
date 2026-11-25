"""Take the 0.50 g box of the same brand instead of the 0.25 g one; the other two are right."""

from ..reference import Reference


class WrongItem(Reference):
    name = "wrong_item"
    ORDER = ("med_03", "med_04", "med_02")
