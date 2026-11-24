from types import SimpleNamespace

from rrl.judge.predicates import PREDICATES, was_set_down

TASK = SimpleNamespace(regions={"inlet": {"min": [-.2, -1., .738], "max": [.2, -.4, .907]}},
                       half_extents={"tote": [.1, .15, .0735]}, shapes={})
P = {"object": "tote", "region": "inlet", "max_gap": .02}


def frame(t, z, held, x=0., y=-.5):
    return {"sim_time": t, "holding": ["tote"] if held else [],
            "objects": {"tote": {"pos": [x, y, z], "quat": [1, 0, 0, 0]}}}


def run(frames):
    return list(was_set_down(SimpleNamespace(frames=frames), TASK, P))


def test_released_resting_on_the_rollers_counts():
    # Bottom at 0.742 when the jaws let go: 4 mm above the region floor.
    frames = [frame(0, .8155, True), frame(.02, .8155, False), frame(.14, .8155, False)]
    assert run(frames) == [False, False, True]


def test_drop_from_height_does_not_count():
    # Let go with the bottom 0.25 m above the floor; it lands later, still not "set down".
    frames = [frame(0, 1.06, True), frame(.02, 1.06, False), frame(.14, .8155, False), frame(.5, .8155, False)]
    assert run(frames) == [False, False, False, False]


def test_release_outside_the_region_and_latest_release_wins():
    outside = [frame(0, .8155, True), frame(.02, .8155, False, x=.5), frame(.14, .8155, False, x=.5)]
    assert run(outside)[-1] is False
    # Set down well, regrasped, then dropped: the latest release decides.
    frames = [frame(0, .8155, True), frame(.02, .8155, False), frame(.14, .8155, False),
              frame(.2, .8155, True), frame(.3, 1.0, True), frame(.32, 1.0, False), frame(.44, .9, False)]
    assert run(frames)[2] is True and run(frames)[-1] is False


def test_registration():
    assert PREDICATES["was_set_down"][1] == ("object", "region", "max_gap")
