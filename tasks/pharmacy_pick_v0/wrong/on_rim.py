"""Aim at the far wall of the basket, so the whole box cannot lie on its floor."""

from ..reference import Reference


class OnRim(Reference):
    name = "on_rim"

    def destination(self):
        # Put the grasp centre just past the wall centreline. The tilted carton
        # still overlaps the rim when the fingers lose contact.
        return super().destination() + [.179, 0., -.02]

    def release(self, destination):
        # Wait for the transport motion to stop before opening above the narrow rim.
        yield self.move(destination, 0., self.closure, .6)
        yield from super().release(destination)
