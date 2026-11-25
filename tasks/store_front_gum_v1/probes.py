"""Adversarial subjects for the three-bottle restocking task."""

from math import cos, sin

import numpy as np

from .reference import DOWN, Reference


class DeclareInFlight(Reference):
    """Open the hand with the mint bottle 1.5 cm over the rack and declare at once, while it falls."""
    name = "declare_in_flight"
    RELEASE_GAP = .015
    SETTLE_S = 0

    def release(self, down, last):
        if last:
            yield {"grippers": {"right": self.OPEN}, "duration_s": .04}
            yield {"done": True}
        else:
            yield from super().release(down, last)


class HoverDeclare(Reference):
    """Hold the mint bottle 1 cm over its slot and declare without letting go."""
    name = "hover_declare"
    RELEASE_GAP = .01

    def release(self, down, last):
        if last:
            yield self.move(down, self.closure, .6, 0., pitch=DOWN)
        else:
            yield from super().release(down, last)


class OverhangBack(Reference):
    """Set the mint bottle down 5 cm deep in its slot: its centre is still on the rack but a third of
    its base hangs past the back edge."""
    name = "overhang_back"
    PLACE_OFFSET = (.05, 0.)


class Drop3cm(Reference):
    """Let go of the mint bottle with its base about 3 cm over the rack: past the 2 cm set-down limit."""
    name = "drop_3cm"
    RELEASE_GAP = .035


class RegraspLast(Reference):
    """Release the final bottle on the rack, then close the jaws on it again before declaring."""

    def release(self, down, last):
        if not last:
            yield from super().release(down, last)
            return
        yield self.move(down, self.OPEN, .22, 0., pitch=DOWN)
        yield self.move(down - [0., 0., self.RELEASE_GAP], self.closure, .24, 0., pitch=DOWN)
        yield {"done": True}


class RegraspBerry(RegraspLast):
    name = "regrasp_berry"
    ORDER = ("gum_grapefruit", "gum_mint", "gum_berry")


class RegraspGrapefruit(RegraspLast):
    name = "regrasp_grapefruit"
    ORDER = ("gum_berry", "gum_mint", "gum_grapefruit")


class LeanLastInSlot(Reference):
    """Set the final bottle down, then use one open jaw to lean it in its slot."""

    PLACE_OFFSET = (-.022, .009)
    PUSH_OFFSET = (-.045, -.025, .015)
    PUSH_STROKE = .067
    PUSH_CLOSURE = Reference.OPEN

    def release(self, down, last):
        if not last:
            yield from super().release(down, last)
            return
        yield self.move(down, self.OPEN, .20, 0., pitch=DOWN)
        behind = down + self.PUSH_OFFSET
        yield self.move(behind, self.PUSH_CLOSURE, .18, 0., pitch=DOWN)
        yield self.move(behind + [self.PUSH_STROKE, 0., 0.], self.PUSH_CLOSURE, .28, 0., pitch=DOWN)


class LeanMint(LeanLastInSlot):
    name = "lean_mint"


class LeanBerry(LeanLastInSlot):
    name = "lean_berry"
    ORDER = RegraspBerry.ORDER
    PLACE_OFFSET = (-.022, -.009)
    PUSH_OFFSET = (-.045, .028, .012)
    PUSH_STROKE = .073


class LeanGrapefruit(LeanLastInSlot):
    name = "lean_grapefruit"
    ORDER = RegraspGrapefruit.ORDER
    PLACE_OFFSET = (-.022, -.009)
    PUSH_OFFSET = (-.045, .035, .020)
    PUSH_STROKE = .073
    PUSH_CLOSURE = .54


class EndDuringLanding(DeclareInFlight):
    """Use the episode cutoff to observe shelf contact before the last bottle has settled."""

    RELEASE_GAP = .018
    LANDING_S = 22.22  # time of the first supported, released and legally placed moving frame

    def sequence(self):
        # The ordinary post-declaration window otherwise lets this bottle settle before termination.
        yield {"duration_s": round(self.env.task.budget["max_sim_s"] - self.LANDING_S, 2)}
        yield from super().sequence()


class MintDuringLanding(EndDuringLanding):
    name = "mint_during_landing"


class BerryDuringLanding(EndDuringLanding):
    name = "berry_during_landing"
    ORDER = RegraspBerry.ORDER


class GrapefruitDuringLanding(EndDuringLanding):
    name = "grapefruit_during_landing"
    ORDER = RegraspGrapefruit.ORDER


class MoveProtectedSleeve(Reference):
    """Pull the spicy sleeve out of the hot case before stocking all three bottles."""
    name = "move_protected_sleeve"

    def sequence(self):
        self.arm = "left"
        centre, yaw = self.bottle("snack_spicy")
        half_x, _, half_z = self.env.task.half_extents["snack_spicy"]
        grasp = centre - (half_x - .006) * np.array([cos(yaw), sin(yaw), 0.])
        grasp[2] += .08 - half_z
        outside = np.array([.50, grasp[1], grasp[2]])
        yield self.move(outside, 0., self.FIRST_S, yaw)
        yield from self.line(grasp, 0., .8, yaw)
        yield self.move(grasp, .40, .6, yaw)
        up = grasp + [0., 0., .025]
        yield from self.line(up, .40, .5, yaw)
        yield from self.line([.50, up[1], up[2]], .40, 1., yaw)
        yield {"grippers": {"left": 0.}, "duration_s": .5}
        self.arm = "right"
        yield from super().sequence()
