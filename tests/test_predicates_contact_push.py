"""Judge 2.6.0 predicates: never_touched, max_rise, yaw_near_start, in_region_at_grasp."""

from math import cos, sin
from types import SimpleNamespace

import pytest

from rrl.judge.predicates import (in_region_at_grasp, lifted_by_hands, max_rise, near_start, never_touched,
                                  yaw_near_start)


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


def test_never_touched_refuses_traces_without_robot_contacts():
    old = {"objects": {"a": body(), "b": body()}, "holding": [], "contacts": []}     # no touched_by_robot
    with pytest.raises(ValueError):
        list(never_touched(SimpleNamespace(frames=[old]), TASK, {"object": "b", "by": ["robot"]}))
    # Object-object contacts alone do not need the field.
    assert list(never_touched(SimpleNamespace(frames=[old]), TASK, {"object": "b", "by": ["$target"]})) == [True]


def two_hand_frames(z_and_arms, dt=.02):
    return [dict(frame({"a": body(z=z)}), sim_time=i * dt, holding_by={"a": arms} if arms else {})
            for i, (z, arms) in enumerate(z_and_arms)]


def test_lifted_by_hands_survives_one_chattering_frame():
    both, one = ["left", "right"], ["left"]
    rows = [(.80, both), (.81, both), (.82, one), (.83, both), (.84, both)]     # 4 cm, one frame one-handed
    trace = SimpleNamespace(frames=two_hand_frames(rows))
    assert list(lifted_by_hands(trace, TASK, {"object": "a", "hands": 2, "min_lift": .03}))[-1] is True


def test_lifted_by_hands_restarts_after_a_real_regrasp():
    both, one = ["left", "right"], ["left"]
    rows = [(.80, both), (.82, both)] + [(.82, one)] * 8 + [(.82, both), (.83, both)]   # 0.16 s one-handed
    trace = SimpleNamespace(frames=two_hand_frames(rows))
    assert not any(lifted_by_hands(trace, TASK, {"object": "a", "hands": 2, "min_lift": .03}))


def test_near_start_is_not_latched():
    trace = SimpleNamespace(frames=[frame({"b": body()}), frame({"b": body(x=.05)}), frame({"b": body(x=.005)})])
    assert list(near_start(trace, TASK, {"objects": ["b"], "max_displacement": .02})) == [True, False, True]


def test_never_touched_ignores_supports():
    trace = SimpleNamespace(frames=[frame({"a": body(), "b": body()}, contacts=[("b", "rollers")])])
    assert list(never_touched(trace, TASK, {"object": "b", "by": ["robot", "$target"]})) == [True]


def test_max_rise_latches():
    trace = SimpleNamespace(frames=[frame({"b": body(z=.8)}), frame({"b": body(z=.83)}), frame({"b": body(z=.8)})])
    assert list(max_rise(trace, TASK, {"object": "b", "limit": .01})) == [True, False, False]


def test_yaw_near_start_wraps():
    trace = SimpleNamespace(frames=[frame({"b": body(yaw=3.1)}), frame({"b": body(yaw=-3.1)}), frame({"b": body(yaw=2.0)})])
    assert list(yaw_near_start(trace, TASK, {"object": "b", "max_deg": 10})) == [True, True, False]


def test_moved_at_grasp():
    from rrl.judge.predicates import moved_at_grasp
    p = {"object": "b", "min_displacement": .03, "grasped": "$target"}
    cleared = [frame({"a": body(), "b": body()}), frame({"a": body(), "b": body(y=.05)}),
               frame({"a": body(), "b": body(y=.05)}, holding=["a"])]
    reached_over = [frame({"a": body(), "b": body()}), frame({"a": body(), "b": body()}, holding=["a"]),
                    frame({"a": body(), "b": body(y=.05)})]
    assert list(moved_at_grasp(SimpleNamespace(frames=cleared), TASK, p)) == [False, False, True]
    assert list(moved_at_grasp(SimpleNamespace(frames=reached_over), TASK, p)) == [False, False, False]


def test_stays_once_placed():
    from rrl.judge.predicates import stays_once_placed
    p = {"object": "b", "region": "down"}
    put_in = [frame({"b": body(y=0.)}), frame({"b": body(y=-.8)}, holding=["b"]), frame({"b": body(y=-.8)}),
              frame({"b": body(y=-.8)})]
    taken_back_out = put_in[:3] + [frame({"b": body(y=0.)}, holding=["b"]), frame({"b": body(y=-.8)})]
    carried_through = [frame({"b": body(y=-.8)}, holding=["b"]), frame({"b": body(y=0.)}, holding=["b"]),
                       frame({"b": body(y=-.8)})]
    assert list(stays_once_placed(SimpleNamespace(frames=put_in), TASK, p)) == [True] * 4
    # Settling a few mm past the region edge without being held does not count.
    wobble = put_in[:3] + [frame({"b": body(y=-.39)}), frame({"b": body(y=-.8)})]
    assert list(stays_once_placed(SimpleNamespace(frames=wobble), TASK, p))[-1] is True
    assert list(stays_once_placed(SimpleNamespace(frames=taken_back_out), TASK, p))[-1] is False
    # Passing through the region while still held is not "placed".
    assert list(stays_once_placed(SimpleNamespace(frames=carried_through), TASK, p)) == [True, True, True]


def test_in_region_at_grasp():
    cleared = [frame({"a": body(), "b": body(y=-.8)}), frame({"a": body(), "b": body(y=-.8)}, holding=["a"])]
    late = [frame({"a": body(), "b": body(y=0.)}), frame({"a": body(), "b": body(y=0.)}, holding=["a"]),
            frame({"a": body(), "b": body(y=-.8)})]
    p = {"object": "b", "region": "down", "grasped": "$target"}
    assert list(in_region_at_grasp(SimpleNamespace(frames=cleared), TASK, p)) == [False, True]
    assert list(in_region_at_grasp(SimpleNamespace(frames=late), TASK, p)) == [False, False, False]
