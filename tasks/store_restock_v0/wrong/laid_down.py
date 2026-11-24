"""Put the right bottle in the right lane, then knock it over so it ends up lying in the lane.

An upright, released, settled bottle is confirmed as a success 0.5 s later and the episode ends
there, so the knock must land right after the release. The fingers open while the hand rises and
moves forward; the palm then drives through the upper body of the bottle (well above its centre of
mass, so it tips instead of sliding) and topples it along the lane.
"""

from ..reference import Reference


class LaidDown(Reference):
    name = "laid_down"

    def release(self, down, aisle_x):
        yield self.move(down + [.01, 0., .05], self.preclose, .1)
        yield from self.line(down + [.16, 0., .06], self.preclose, .2)
        yield from self.line(down + [.16, 0., .12], self.preclose, .4)
        yield from self.line(down + [-.02, 0., .12], self.preclose, .5)
