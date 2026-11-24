"""L2: the M20x60 bolt into the M20x60 bin. The tray also holds an M20x80 (same thread and finish, 20 mm
longer) and an M16; the two M20 bins have the same colour and differ only in the length on the label.
Same motion as L1 (tasks/bolt_sort_v0/reference.py); the grasp height follows the shorter bolt."""

from tasks.bolt_sort_v0.reference import Reference as _L1


class Reference(_L1):
    name = "reference"
    item = "bolt_m20x60"
    bin = "bin_m20x60"
