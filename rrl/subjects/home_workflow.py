"""Observation-only baseline for the two fixed-counter household workflows."""

from math import ceil, cos, radians, sin

import numpy as np

from scenes.home_kitchen_v0.workflows import CUP_HEIGHT, DEST, DEST_TOP, SOURCE, TOP
from . import Subject


DOWN = radians(80)
QUAT = [cos(DOWN / 2), 0., sin(DOWN / 2), 0.]
OPEN = .60
GRIP = .74


def cue_counts(image):
    """Count saturated pixels on the two physical tags, ignoring neutral workcell materials."""
    r, g, b = np.moveaxis(np.asarray(image, dtype=np.int32), -1, 0)
    pink = (r > 85) & (b > 64) & (r > b) & (r - g > 24) & (b - g > 10)
    green = (g > 128) & (g - r > 33) & (g - b > 34)
    return int(np.count_nonzero(pink)), int(np.count_nonzero(green))


def decode(image):
    counts = cue_counts(image)
    route = int(counts[1] > counts[0])
    return route if counts[route] >= 30 and counts[route] > 4 * counts[1-route] else None


class Workflow(Subject):
    control_mode = "ee_position"
    setting = "pack"
    fixed = False

    def reset(self, rng):
        super().reset(rng)
        self.motion = self.sequence()
        self.tcp = None
        self.observation = None
        self.last_action = None
        self.ik_retries = 0

    def act(self, observation):
        self.observation = observation
        feedback = observation["feedback"]
        if feedback and not feedback.get("ok", True):
            error = feedback["error"]
            # A rejected IK action is atomic. The solver can try its next seeds at the same pose.
            if error.startswith("IK failed:") and self.ik_retries < 2:
                self.ik_retries += 1
                return self.last_action
            raise RuntimeError(error)
        self.ik_retries = 0
        self.last_action = next(self.motion, {"done": True})
        return self.last_action

    def move(self, xyz, grip, duration):
        self.tcp = np.asarray(xyz, dtype=float)
        return dict(arm="right", position=self.tcp.tolist(), quat=QUAT, grippers={"right": grip},
                    duration_s=round(duration, 6))

    def line(self, xyz, grip, duration):
        start, end = self.tcp.copy(), np.asarray(xyz, dtype=float)
        n = max(1, ceil(np.linalg.norm(end - start) / .05))
        weights = np.ones(n)
        if n > 2:
            weights[[0, -1]] = 2
        period = self.observation["spec"]["control_period_s"]
        for i, weight in enumerate(weights, 1):
            dt = max(1, ceil(round(duration * weight / weights.sum() / period, 8))) * period
            yield self.move(start + i/n * (end - start), grip, dt)

    def transfer(self, cup, slot):
        grasp = np.asarray([*SOURCE[cup], TOP+CUP_HEIGHT - .0001])
        clear = TOP + CUP_HEIGHT + .125
        above = [*grasp[:2], TOP + CUP_HEIGHT + .08]
        if self.tcp is None:
            if cup == 0:
                # Enter this side near the table from an already reachable forearm pose.
                yield self.move([*SOURCE[2], above[2]], OPEN, 1.8)
                yield from self.line(above, OPEN, .95)
            else:
                yield self.move(above, OPEN, 1.8)
        else:
            yield from self.line([*grasp[:2], clear], OPEN, 1.15)
        yield from self.line(grasp, OPEN, .63)
        yield self.move(grasp, GRIP, .5)
        yield from self.line([*grasp[:2], clear], GRIP, .7)
        xy = DEST[slot]
        yield from self.line([*xy, clear], GRIP, 1.3)
        down = np.asarray([*xy, DEST_TOP + CUP_HEIGHT + .004])
        yield from self.line(down, GRIP, .65)
        yield self.move(down, OPEN, .46)
        yield from self.line([*xy, clear], OPEN, .58)
        yield {"duration_s": .30}

    def sequence(self):
        if self.setting == "reset":
            # Remove the occluder before looking at the previously covered mark.
            yield from self.transfer(2, 2)
            route = 0 if self.fixed else decode(self.observation["images"]["head"])
            if route is None:
                yield {"done": True}
                return
            cups = (0, 1) if route == 0 else (1, 0)
            for slot, cup in enumerate(cups):
                yield from self.transfer(cup, slot)
        else:
            route = 0 if self.fixed else None
            if not self.fixed:
                for yaw in (-1.02, 1.02):
                    yield {"joints": {"head_joint1": yaw, "head_joint2": .10}, "duration_s": .82}
                    route = decode(self.observation["images"]["head"])
                    if route is not None:
                        break
                yield {"joints": {"head_joint1": 0., "head_joint2": .45}, "duration_s": .8}
            if route is None:
                yield {"done": True}
                return
            cups = (0, 1, 2) if route == 0 else (1, 2, 0)
            for slot, cup in enumerate(cups):
                yield from self.transfer(cup, slot)
        yield {"done": True}
