"""Pick out the M20 correctly but drop it into the M24 bin."""

from ..reference import Reference


class WrongBin(Reference):
    name = "wrong_bin"
    bin = "bin_m24"
