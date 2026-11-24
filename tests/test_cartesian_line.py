from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("mujoco")

from rrl.subjects.cartesian import CartesianScript


class _Fixed(CartesianScript):
    def sequence(self):
        yield self.move([0., 0., 1.], .2, 1.)
        yield from self.line([.3, -.4, 1.], .5, 2.)


def _script(base_pos=(0., 0., 0.)):
    body = SimpleNamespace(xpos=np.array(base_pos, dtype=float), xquat=np.array([1., 0, 0, 0]), xmat=np.eye(3).ravel())
    env = SimpleNamespace(data=SimpleNamespace(body=lambda name: body), robot={"base_body": "base"},
                          scene={"control_period_s": .02})
    s = _Fixed()
    s.bind(env)
    s.reset(np.random.default_rng(0))
    return s


def test_line_segments_are_straight_short_and_end_exactly():
    s = _script(base_pos=(.1, 0., 0.))
    actions = [s.act({}) for _ in range(20)]
    moves = [a for a in actions if "position" in a]
    pts = np.array([m["position"] for m in moves]) + [.1, 0., 0.]     # back to world frame
    start, end = np.array([0., 0., 1.]), np.array([.3, -.4, 1.])
    path = pts[1:]
    assert np.allclose(path[-1], end)
    assert len(path) == int(np.ceil(.5 / s.step_m))
    steps = np.linalg.norm(np.diff(np.vstack([start, path]), axis=0), axis=1)
    assert steps.max() <= s.step_m + 1e-12
    # Every point lies on the start-end segment.
    direction = (end - start) / np.linalg.norm(end - start)
    rel = path - start
    assert np.allclose(rel - np.outer(rel @ direction, direction), 0)
    # Each segment is a whole number of 20 ms control periods, and together they last at least 2 s.
    durations = [m["duration_s"] for m in moves[1:]]
    assert all(abs(d / .02 - round(d / .02)) < 1e-9 for d in durations)
    assert 2. <= sum(durations) < 2. + .02 * len(durations)
    assert all(m["grippers"]["right"] == .5 for m in moves[1:])
    assert actions[len(moves)] == {"done": True}
