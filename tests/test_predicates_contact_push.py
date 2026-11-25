"""Judge 2.6.0 predicates: never_touched, max_rise, yaw_near_start, in_region_at_grasp."""

from math import cos, sin
from types import SimpleNamespace

from rrl.judge.predicates import in_region_at_grasp, max_rise, never_touched, yaw_near_start


def body(x=0., y=0., z=0., yaw=0.):
    return {"pos": [x, y, z], "quat": [cos(yaw / 2), 0., 0., sin(yaw / 2)], "lin_vel": [0., 0., 0.]}


def frame(objects, holding=(), contacts=(), touched=()):
    return {"objects": objects, "holding": list(holding), "contacts": [list(c) for c in contacts],
            "touched_by_robot": list(touched)}


TASK = SimpleNamespace(target="a", half_extents={"a": [.1, .1, .1], "b": [.1, .1, .1]}, shapes={},
                       regions={"down": {"min": [-1., -1., -1.], "max": [1., -.5, 1.]}})


def test_never_touched_by_object_and_robot():
    frames = [frame({"a": body(), "b": body()}),
              frame({"a": body(), "b": body()}, contacts=[("a", "b")]),
              frame({"a": body(), "b": body()})]
    trace = SimpleNamespace(frames=frames)
    assert list(never_touched(trace, TASK, {"object": "b", "by": ["$target"]})) == [True, False, False]
    robot = SimpleNamespace(frames=[frame({"a": body(), "b": body()}), frame({"a": body(), "b": body()}, touched=["b"])])
    assert list(never_touched(robot, TASK, {"object": "b", "by": ["robot"]})) == [True, False]
    assert list(never_touched(robot, TASK, {"object": "b", "by": ["$target"]})) == [True, True]


def test_never_touched_ignores_supports():
    trace = SimpleNamespace(frames=[frame({"a": body(), "b": body()}, contacts=[("b", "rollers")])])
    assert list(never_touched(trace, TASK, {"object": "b", "by": ["robot", "$target"]})) == [True]


def test_max_rise_latches():
    trace = SimpleNamespace(frames=[frame({"b": body(z=.8)}), frame({"b": body(z=.83)}), frame({"b": body(z=.8)})])
    assert list(max_rise(trace, TASK, {"object": "b", "limit": .01})) == [True, False, False]


def test_yaw_near_start_wraps():
    trace = SimpleNamespace(frames=[frame({"b": body(yaw=3.1)}), frame({"b": body(yaw=-3.1)}), frame({"b": body(yaw=2.0)})])
    assert list(yaw_near_start(trace, TASK, {"object": "b", "max_deg": 10})) == [True, True, False]


def test_in_region_at_grasp():
    cleared = [frame({"a": body(), "b": body(y=-.8)}), frame({"a": body(), "b": body(y=-.8)}, holding=["a"])]
    late = [frame({"a": body(), "b": body(y=0.)}), frame({"a": body(), "b": body(y=0.)}, holding=["a"]),
            frame({"a": body(), "b": body(y=-.8)})]
    p = {"object": "b", "region": "down", "grasped": "$target"}
    assert list(in_region_at_grasp(SimpleNamespace(frames=cleared), TASK, p)) == [False, True]
    assert list(in_region_at_grasp(SimpleNamespace(frames=late), TASK, p)) == [False, False, False]
