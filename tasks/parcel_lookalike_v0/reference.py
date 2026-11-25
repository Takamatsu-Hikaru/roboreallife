"""L2: two cartons of the same size, colour, prefix and sort code; only the order of the last digits
tells them apart (4471 / 4147). Same motion as L1, applied to the carton ending 4471 wherever it stands.
"""

from tasks.parcel_induct_v0.reference import Reference as _Base


class Reference(_Base):
    name = "reference"
    item = "parcel_02"
