from math import cos, radians, sin
from types import SimpleNamespace

from rrl.judge.predicates import PREDICATES, upright


def frames_tilted(*degrees, axis="x"):
    frames = []
    for d in degrees:
        h = radians(d) / 2
        quat = [cos(h), sin(h), 0, 0] if axis == "x" else [cos(h), 0, sin(h), 0]
        frames.append({"objects": {"bottle": {"quat": quat}}})
    return SimpleNamespace(frames=frames)


def test_upright_threshold_both_axes():
    p = {"object": "bottle", "max_tilt_deg": 15}
    for axis in ("x", "y"):
        assert list(upright(frames_tilted(0, 14.9, 15.0, 15.1, 90, 180, axis=axis), None, p)) == \
            [True, True, True, False, False, False]


def test_yaw_does_not_count_as_tilt():
    h = radians(170) / 2
    trace = SimpleNamespace(frames=[{"objects": {"bottle": {"quat": [cos(h), 0, 0, sin(h)]}}}])
    assert list(upright(trace, None, {"object": "bottle", "max_tilt_deg": 1})) == [True]


def test_unnormalised_quaternion_and_registration():
    trace = SimpleNamespace(frames=[{"objects": {"bottle": {"quat": [2, 0, 0, 0]}}}])
    assert list(upright(trace, None, {"object": "bottle", "max_tilt_deg": 5})) == [True]
    assert PREDICATES["upright"][1] == ("object", "max_tilt_deg")
