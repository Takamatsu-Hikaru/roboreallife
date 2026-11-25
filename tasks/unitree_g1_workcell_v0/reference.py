"""A straight open-hand push on the G1 fixed workcell."""

from rrl.subjects.scripted import Noop, Scripted


class Reference(Scripted):
    name = "reference"
    control_mode = "ee_position"

    def reset(self, rng):
        super().reset(rng)
        self.actions = iter((
            self.reach(.220, .055, 1.0),
            self.reach(.300, .055, .8),
            self.reach(.378, .055, 1.1),
            self.reach(.250, .084, 1.0),
            {"duration_s": .6},
            {"done": True},
        ))

    @staticmethod
    def reach(x, z, duration):
        return {"arm": "right", "position": [x, -.184, z], "quat": [1, 0, 0, 0],
                "duration_s": duration, "grippers": {"right": 0.0}}

    def act(self, observation):
        return next(self.actions, {"done": True})
