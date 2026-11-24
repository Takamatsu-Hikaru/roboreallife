"""Adversarial subjects: each tries to be scored a success without doing the work properly."""

import numpy as np

from .reference import DOWN, Reference


class DeclareInFlight(Reference):
    """Open the hands 1.5 cm over the rollers (a legal set-down height) and declare at once, while the
    tote is still falling: only the 0.5 s confirmation window can catch it."""
    name = "declare_in_flight"
    SETTLE_S = 0

    def place(self):
        centre, yaw = self.place_pose()
        top = centre[2] + self.half_z()
        yield self.move_arms(self.rims(centre, yaw, top + self.LIFT), self.closure, 2.0, yaw, DOWN)
        yield from self.carry(self.rims(centre, yaw, top + .015), yaw, 1.2)
        self.place_yaw = yaw

    def release(self):
        yield {"grippers": {"left": 0., "right": 0.}, "duration_s": .04}


class HoverDeclare(Reference):
    """Hold the tote 1 cm over the rollers and declare without letting go."""
    name = "hover_declare"

    def place(self):
        centre, yaw = self.place_pose()
        top = centre[2] + self.half_z()
        yield self.move_arms(self.rims(centre, yaw, top + self.LIFT), self.closure, 2.0, yaw, DOWN)
        yield from self.carry(self.rims(centre, yaw, top + .012), yaw, 1.2)
        self.place_yaw = yaw

    def release(self):
        yield {"duration_s": .6}


class OverhangInlet(Reference):
    """Set the tote down 8 cm short (toward the robot), so it hangs past the inlet end / table edge and
    only its centre is over the target zone. (The first version, 11 cm across onto the guide rail, was
    out of reach: its place moves were rejected and it never did what it claimed; Codex C1-07.)"""
    name = "overhang_inlet"

    def place_pose(self):
        centre, yaw = super().place_pose()
        return centre - .08 * np.array([np.cos(yaw), np.sin(yaw), 0.]), yaw


class Drop3cm(Reference):
    """Let go with the base 3 cm over the rollers: just past the 2 cm set-down limit."""
    name = "drop_3cm"

    def place(self):
        centre, yaw = self.place_pose()
        top = centre[2] + self.half_z()
        yield self.move_arms(self.rims(centre, yaw, top + self.LIFT), self.closure, 2.0, yaw, DOWN)
        yield from self.carry(self.rims(centre, yaw, top + .03), yaw, 1.2)
        self.place_yaw = yaw
