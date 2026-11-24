"""Privileged poses in, ordinary right-arm end-effector actions out: sort one bolt into its bin."""

import numpy as np

from rrl.subjects.cartesian import CartesianScript


class Reference(CartesianScript):
    name = "reference"
    item = "bolt_m20"
    bin = "bin_m20"
    closure = 1.0          # pads reach the 20 mm shank at ~94% closure; command fully closed so the servo squeezes at its force cap
    preclose = .55         # ~68 mm opening: clears the shank and the bolts 100 mm away

    def sequence(self):
        s = self.env.scene["sort"]
        half_z = self.env.task.half_extents[self.item][2]
        centre = self.env.data.body(self.item).xpos.copy()
        bottom = centre[2] - half_z
        # Pads close on the shank at 60% of the bolt height, on the bolt axis (the palm is 53 mm back).
        grasp = np.array([centre[0], centre[1], bottom + 1.2 * half_z])
        behind = grasp - [.09, 0., 0.]
        # Leave the tucked start pose through a central waypoint (the IK is local).
        yield self.move([.40, -.45, 1.00], self.preclose, 1.0)
        yield from self.line(behind + [0., 0., .10], self.preclose, 1.0)
        yield from self.line(behind, self.preclose, .7)
        yield from self.line(grasp, self.preclose, .8)
        yield self.move(grasp, self.preclose, .2)
        yield self.move(grasp, self.closure, .6)
        # Lift the bolt clear of the tray rim and the other bolts, then cross to the bin.
        high = s["bin_rim_z_m"] + (grasp[2] - bottom) + .03
        yield from self.line(grasp + [0., 0., .03], self.closure, .5)
        yield from self.line([grasp[0] - .03, grasp[1], high], self.closure, .8)
        bin_y = s["bins_y_m"][self.bin]
        # In front of the bins; x 0.58 cannot hold this height in front of the body.
        yield from self.line([s["bin_x_m"] - .06, bin_y, high], self.closure, 1.4)
        over = np.array([s["bin_x_m"], bin_y, high])
        yield from self.line(over, self.closure, .5)
        down = over - [0., 0., .04]
        yield from self.line(down, self.closure, .5)
        yield from self.release(down)
        yield {"done": True}

    def release(self, down):
        yield self.move(down, self.preclose, .4)
        yield from self.line(down + [0., 0., .06], self.preclose, .4)
        yield from self.line(down + [-.07, 0., .06], self.preclose, .5)
