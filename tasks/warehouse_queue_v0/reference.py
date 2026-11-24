"""L2: the same moves as L1; the free inlet stretch ends 2 cm past the new tote's far edge."""

from tasks.warehouse_tote_v0.reference import DOWN, Reference as _Base  # noqa: F401 (DOWN is used by wrong solutions)


class Reference(_Base):
    name = "reference"
