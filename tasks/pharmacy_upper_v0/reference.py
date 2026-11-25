"""L2: the same pick as L1, one shelf level up (1.06 m): the hand travels along a higher aisle lane.

The travel moves are steered (steering.py). Unsteered, the far slots left the elbow in a posture from
which the move back along the aisle flipped the arm and flung the box (pharmacy_upper p5 shelf_01)."""

from tasks.pharmacy_pick_v0.reference import Reference as _Base

from .steering import SteeredPick


class Reference(SteeredPick, _Base):
    name = "reference"
    AISLE_Z = 1.10
