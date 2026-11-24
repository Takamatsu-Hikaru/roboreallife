"""Stock all three, neatly, but with the blueberry and grapefruit bottles in each other's slots."""

from ..reference import Reference


class Swapped(Reference):
    name = "swapped"
    SLOT_OF = {"gum_berry": "gum_grapefruit", "gum_grapefruit": "gum_berry"}
