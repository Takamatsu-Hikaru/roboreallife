"""Do L1 straight away, ignoring the tote stopped in the inlet."""

from ..reference import Reference


class SkipPush(Reference):
    name = "skip_push"

    def make_room(self):
        return iter(())
