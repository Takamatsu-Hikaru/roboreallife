"""Ignore the blocked inlet: always set the tote on the conveyor."""

from ..reference import Reference


class AlwaysConveyor(Reference):
    name = "always_conveyor"
    MODE = "conveyor"
