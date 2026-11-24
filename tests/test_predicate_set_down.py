from math import cos, radians, sin
from types import SimpleNamespace

from rrl.judge.predicates import PREDICATES, lifted_by_hands, was_set_down

TASK = SimpleNamespace(regions={"inlet": {"min": [-.2, -1., .738], "max": [.2, -.4, .907]}},
                       half_extents={"tote": [.1, .15, .0735]}, shapes={})
P = {"object": "tote", "region": "inlet", "max_gap": .02}
REST = .8155          # tote centre resting on the rollers (base 0.742)


def frame(t, z, held, x=0., y=-.6, tilt_deg=0., by=("left", "right")):
    h = radians(tilt_deg) / 2
    return {"sim_time": t, "holding": ["tote"] if held else [],
            "holding_by": {"tote": list(by)} if held else {},
            "objects": {"tote": {"pos": [x, y, z], "quat": [cos(h), sin(h), 0, 0]}}}


def carry_then(release_z, **kw):
    """Pick up from the AMR (lift 8 cm), carry, then let go at release_z (and rest)."""
    return [frame(0, .8135, True), frame(.5, .8935, True), frame(1., release_z, True, **kw),
            frame(1.02, release_z, False, **kw), frame(1.14, REST, False), frame(1.6, REST, False)]


def run(frames):
    return list(was_set_down(SimpleNamespace(frames=frames), TASK, P))


def test_set_down_after_a_carry_counts():
    assert run(carry_then(REST))[-1] is True


def test_drop_from_height_does_not_count():
    assert run(carry_then(1.06))[-1] is False


def test_release_outside_or_overhanging_the_region():
    assert run(carry_then(REST, x=.5))[-1] is False
    # Centre inside, front edge 4 cm past the region end (y max -0.4): later slides in, still no.
    assert run(carry_then(REST, y=-.46))[-1] is False


def test_tilted_release_does_not_count_even_if_it_rights_itself():
    assert run(carry_then(REST + .01, tilt_deg=30))[-1] is False
    assert run(carry_then(REST, tilt_deg=8))[-1] is True


def test_low_regrasp_after_a_high_release_does_not_count():
    # Carried and dropped from height, then pinched on the rollers (no lift) and released low.
    frames = carry_then(1.06) + [frame(2., REST, True), frame(2.5, REST, True),
                                 frame(2.52, REST, False), frame(2.64, REST, False)]
    assert run(frames)[-1] is False


def test_lifted_by_hands_needs_both_arms_at_once():
    p = {"object": "tote", "hands": 2, "min_lift": .03}
    one = [frame(0, .8135, True, by=("right",)), frame(.5, .8935, True, by=("right",))]
    two = [frame(0, .8135, True), frame(.5, .8935, True)]
    assert list(lifted_by_hands(SimpleNamespace(frames=one), TASK, p))[-1] is False
    assert list(lifted_by_hands(SimpleNamespace(frames=two), TASK, p)) == [False, True]


def test_registration():
    assert PREDICATES["was_set_down"][1] == ("object", "region", "max_gap")
    assert PREDICATES["lifted_by_hands"][1] == ("object", "hands", "min_lift")
