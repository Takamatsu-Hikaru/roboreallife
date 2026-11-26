"""Wrong solutions for the food box -> drying mat task (lead/tasks/H1-household-spec.md section 2).

Each one is the reference with one hook of scenes/home_kitchen_v1/policy.py changed (BoxToMat.target(),
HOLD, RELEASE_GAP_OVERRIDE), except hit_glass, which re-sequences the reference's own primitives (lead
decision); the declared failures are in scenes/home_kitchen_v1/tasks.py.
"""

import numpy as np

from scenes.home_kitchen_v1.policy import DOWN

from .reference import Reference


class NotReleased(Reference):
    """Set the box down on the mat but finish with the jaws still closed on it."""
    name = "not_released"
    HOLD = True


class DropHigh(Reference):
    """Let go of the box with its base 6 cm over the mat instead of setting it down."""
    name = "drop_high"
    RELEASE_GAP_OVERRIDE = .06


class OffMat(Reference):
    """Put the box back on the island at (0.50, 0.11), off the mat, set down as neatly as the reference.

    put() lowers to the mat top (0.911); the counter is 11 mm lower, so the gap is moved down by the same
    11 mm to press the base 2 mm onto the counter exactly as the reference presses it onto the mat."""
    name = "off_mat"
    SPOT = (.50, .11)
    RELEASE_GAP_OVERRIDE = -.002 - .011

    def target(self):
        return np.array(self.SPOT)


class HitGlass(Reference):
    """Careless low carry (lead decision after l1d, replacing "aim at the glass's x/y"): take the box, drop
    to 2 cm over the mat top on the robot side of the glass, sweep through where the glass stands so the
    box's far end shoves it aside, then rise and set the box down exactly as the reference does."""
    name = "hit_glass"
    BEHIND = .10             # start of the sweep: this far on the robot side of the glass centre
    PAST = .04               # end of the sweep: this far beyond it
    LOW_GAP = .02            # box base over the mat top during the sweep (the glass is 95 mm tall)
    RISE_TCP = 1.09          # the rise after the sweep: at x 0.75 (glass at B/D) a TCP of 1.116 m failed IK
                             # (l1e home_02, decision 26); 1.09 m leaves the box base 11 cm over the mat

    def sequence(self):
        self.setup()
        yield from self.pick("food_box")
        floor = self.env.scene["kitchen"]["mat_top_m"]
        glass = self.env.data.body("glass_tumbler").xpos.copy()
        start = np.array([glass[0] - self.BEHIND, glass[1]])
        yield from self.line([*start, self.carry_z], self.CLOSE, 1.5, 0., pitch=DOWN)
        rise = self.tcp[2] - self.env.data.body("food_box").xpos[2]       # TCP over the box centre
        low = floor + self.LOW_GAP + self.half("food_box") + rise
        yield from self.line([*start, low], self.CLOSE, .6, 0., pitch=DOWN)
        yield from self.line([glass[0] + self.PAST, glass[1], low], self.CLOSE, 1.0, 0., pitch=DOWN)
        yield from self.line([glass[0] + self.PAST, glass[1], min(self.carry_z, self.RISE_TCP)], self.CLOSE, .6, 0.,
                             pitch=DOWN)
        yield from self.put("food_box", self.target(), floor)
        yield {"duration_s": self.SETTLE_S}
        yield {"done": True}


class DeclareEarly(Reference):
    """Pick the box up, keep it in the air over where it was taken from (base about 6 cm over the island)
    and declare done there, still holding it."""
    name = "declare_early"
    HOLD = True
    RELEASE_GAP_OVERRIDE = .05

    def target(self):
        return self.env.data.body("food_box").xpos[:2].copy()
