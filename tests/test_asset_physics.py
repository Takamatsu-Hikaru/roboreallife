from pathlib import Path

import pytest

pytest.importorskip("mujoco")

from rrl.assets.library import AssetLibrary
from rrl.assets.physics import push, scene_option, tilt

ROOT = Path(__file__).resolve().parents[1]
STORE = scene_option(ROOT / "scenes" / "store_restock_v0" / "scene.xml")


def test_bottle_tips_on_a_slope_before_it_slides():
    result = tilt(AssetLibrary(ROOT / "assets" / "store"), "drink_01", STORE)
    print(result)
    assert result["expected_event"] == "tip" and result["passed"]


def test_box_slides_on_a_slope_at_its_friction_angle():
    result = tilt(AssetLibrary(ROOT / "assets" / "parcel"), "parcel_01", STORE)
    assert result["expected_event"] == "slide" and result["passed"]


def test_bottle_slides_when_pushed_low_and_tips_when_pushed_high():
    result = push(AssetLibrary(ROOT / "assets" / "store"), "drink_01", STORE)
    assert [row["event"] for row in result["trials"]] == ["slide", "tip"] and result["passed"]


def test_default_contact_settings_let_a_medicine_box_creep():
    """Documents why scenes use the elliptic cone: with MuJoCo defaults the box slides far too early."""
    library = AssetLibrary(ROOT / "assets" / "pharmacy")
    assert not tilt(library, "med_01", {})["passed"]
    assert tilt(library, "med_01", STORE)["passed"]
