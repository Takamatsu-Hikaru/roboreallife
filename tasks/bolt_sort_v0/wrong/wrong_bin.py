"""Drop the M20 bolt into the neighbouring M24 bin."""

from ..reference import Reference


class WrongBin(Reference):
    name = "wrong_bin"
    bin = "bin_m24"
