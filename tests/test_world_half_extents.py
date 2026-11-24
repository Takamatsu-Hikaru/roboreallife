from math import cos, radians, sin, sqrt

import pytest

from rrl.judge.predicates import world_half_extents


def yaw(deg):
    h = radians(deg) / 2
    return [cos(h), 0, 0, sin(h)]


def pitch(deg):
    h = radians(deg) / 2
    return [cos(h), 0, sin(h), 0]


def test_cylinder_turned_about_its_axis_keeps_its_width():
    half = [.0325, .0325, .1025]
    for d in (0, 30, 70, 135):
        assert world_half_extents(yaw(d), half, "cylinder") == pytest.approx((.0325, .0325, .1025))
    # The box model of the same bottle widens when turned: the reason cylinders are declared.
    assert world_half_extents(yaw(70), half)[1] > .041


def test_cylinder_lying_along_x():
    ex = world_half_extents(pitch(90), [.0325, .0325, .1025], "cylinder")
    assert ex == pytest.approx((.1025, .0325, .0325))


def test_cylinder_tilted_45():
    r, h = .0325, .1025
    ex = world_half_extents(pitch(45), [r, r, h], "cylinder")
    a = sqrt(.5)
    assert ex == pytest.approx((r*sqrt(1 - a*a) + h*a, r, r*sqrt(1 - a*a) + h*a))


def test_box_default_unchanged():
    assert world_half_extents(yaw(90), [.1, .2, .3]) == pytest.approx((.2, .1, .3))
