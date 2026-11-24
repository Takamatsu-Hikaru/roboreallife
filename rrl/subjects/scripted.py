"""Trusted benchmark fixtures may inspect the environment through self.env."""

from . import Subject


class Scripted(Subject):
    type = "scripted"

    def bind(self, env):
        self.env = env


class Noop(Scripted):
    name = "noop"

    def act(self, observation):
        return {"duration_s": observation["spec"]["control_period_s"]}


class DeclareDone(Scripted):
    name = "declare_done"

    def act(self, observation):
        return {"done": True}


class JointWave(Scripted):
    name = "joint_wave"

    def reset(self, rng):
        super().reset(rng)
        self.index = 0

    def act(self, observation):
        spec = observation["spec"]
        joint = next(iter(spec["arms"].values()))["joints"][0]
        if self.index == 0:
            self.start = observation["proprioception"]["joints"][joint]
        offset = (0.10, -0.10, 0.0)[self.index % 3]
        self.index += 1
        return {"joints": {joint: self.start + offset}, "duration_s": 15 * spec["control_period_s"]}


SUBJECTS = {cls.name: cls for cls in (Noop, DeclareDone, JointWave)}
