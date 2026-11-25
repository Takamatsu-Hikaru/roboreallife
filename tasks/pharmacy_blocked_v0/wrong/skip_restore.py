"""Deliver the target but leave the blocking box in the slot it was set aside to."""

from ..reference import Reference


class SkipRestore(Reference):
    name = "skip_restore"
    RESTORE = False
