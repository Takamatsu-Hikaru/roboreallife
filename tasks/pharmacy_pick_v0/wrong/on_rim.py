"""Aim at the far wall of the basket, so the whole box cannot lie on its floor."""

from ..reference import Reference


class OnRim(Reference):
    name = "on_rim"

    def destination(self):
        # Put the grasp centre past the wall centreline so the carton straddles the rim when the
        # fingers lose contact. Under the scene's elliptic-cone contacts (task 0.3.0) a release at
        # +.179 slid the carton into the basket (success on shelf_01). At +.192 it stays on the rim
        # or tips off outside; it never ended inside in the sweep (2 states x 2 release heights).
        # Balancing on a narrow rim is chaotic, so the declared failures are inside and supported.
        return super().destination() + [.192, 0., -.02]

    def release(self, destination):
        # Wait for the transport motion to stop before opening above the narrow rim.
        yield self.move(destination, 0., self.closure, .6)
        yield from super().release(destination)
