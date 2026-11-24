"""Ignore the open inlet: always stage the tote on the stand."""

from ..reference import Reference


class AlwaysStage(Reference):
    name = "always_stage"
    MODE = "stage"
