"""Put the right parcel on the belt, but upstream of the yellow induction frame."""

from ..reference import Reference


class OutsideFrame(Reference):
    name = "outside_frame"
    drop_y_offset = -.30
