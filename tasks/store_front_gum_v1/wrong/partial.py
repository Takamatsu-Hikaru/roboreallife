"""Stock blueberry and grapefruit, then declare done with the mint bottle still in the carton."""

from ..reference import Reference


class Partial(Reference):
    name = "partial"
    ORDER = ("gum_berry", "gum_grapefruit")
