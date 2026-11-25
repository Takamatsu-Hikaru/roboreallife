from types import SimpleNamespace

from rrl.judge.predicates import placed_in_order


def frame(*, held=(), contacts=()):
    poses = {obj: {"pos": [0.5, 0.5, 0.2], "quat": [1., 0., 0., 0.], "lin_vel": [0., 0., 0.]}
             for obj in ("blue", "white")}
    return {"objects": poses, "holding": list(held), "contacts": list(contacts)}


def score(*frames):
    bounds = {"min": [0., 0., 0.], "max": [1., 1., 0.1]}
    task = SimpleNamespace(regions={"first": bounds, "second": bounds})
    trace = SimpleNamespace(frames=frames)
    return list(placed_in_order(trace, task, {"objects": ["blue", "white"], "surfaces": ["first", "second"]}))


def test_sequence_tracks_assigned_objects_after_grasp():
    assert score(frame(contacts=[("first", "blue")]), frame(held=["blue", "white"]),
                 frame(contacts=[("first", "white")]), frame(contacts=[("first", "blue")]),
                 frame(contacts=[("second", "white")])) == [False, False, False, False, True]


def test_late_correction_does_not_repair_reversed_sequence():
    assert score(frame(held=["blue", "white"]), frame(contacts=[("second", "white")]),
                 frame(contacts=[("first", "blue")])) == [False, False, False]


def test_simultaneous_placements_do_not_have_an_order():
    assert score(frame(held=["blue", "white"]),
                 frame(contacts=[("first", "blue"), ("second", "white")])) == [False, False]
