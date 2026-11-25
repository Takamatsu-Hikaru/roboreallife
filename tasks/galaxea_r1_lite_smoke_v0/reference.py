"""Grasp one calibration block and keep it above the worktop."""

from rrl.subjects.cartesian import CartesianScript
from rrl.subjects.scripted import Noop


__all__ = ["Reference", "Noop"]


class Reference(CartesianScript):
    name = "reference"

    def sequence(self):
        centre = self.env.data.body(self.env.task.target).xpos.copy()
        grasp = centre + [0, 0, .004]
        yield self.move(grasp + [0, 0, .08], 0, 1.12)
        yield from self.line(grasp, 0, .72)
        yield self.move(grasp, 1, .56)
        lift = grasp + [0, 0, .08]
        yield from self.line(lift, 1, .88)
        yield self.move(lift, 1, .48)
        yield {"done": True}
