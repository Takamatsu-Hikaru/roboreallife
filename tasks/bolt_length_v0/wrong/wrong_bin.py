"""Drop the M20x60 bolt into the neighbouring M20x80 bin (same colour, the label's length not read)."""

from ..reference import Reference


class WrongBin(Reference):
    name = "wrong_bin"
    bin = "bin_m20x80"
