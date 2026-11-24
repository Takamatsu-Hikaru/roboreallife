from types import SimpleNamespace

import pytest

pytest.importorskip("mitsuba")
mujoco = pytest.importorskip("mujoco")
import numpy as np

from rrl.sim.quality import render_quality
from rrl.sim.render import Renderer


SCENE = """
<mujoco>
  <asset>
    <mesh name="marker" file="marker.obj"/>
    <texture name="label" type="2d" builtin="checker" width="32" height="32"
             rgb1=".03 .06 .85" rgb2=".08 .15 .65"/>
    <material name="label" texture="label" rgba="1 1 1 1" roughness=".7"/>
  </asset>
  <worldbody>
    <camera name="top" pos=".08 -.07 3.2" fovy="45"/>
    <light pos="0 0 3" dir=".15 .1 -1" type="directional"
           diffuse=".8 .8 .8" intensity="140000"/>
    <light pos="1 0 2" type="point" diffuse=".7 .7 .7" intensity="2000"/>
    <geom type="plane" group="2" size="3 3 .05" rgba=".38 .38 .38 1"/>
    <geom name="red" type="box" group="2" pos="-.6 .36 .18" size=".2 .24 .18"
          rgba=".8 .06 .07 1"/>
    <geom name="green" type="cylinder" group="2" pos=".62 .24 .19" size=".21 .19"
          rgba=".06 .8 .07 1"/>
    <body pos="-.30 -.47 .02">
      <joint name="mesh_slide" type="slide" axis="1 0 0"/>
      <geom name="blue" type="mesh" group="2" mesh="marker" material="label"/>
    </body>
  </worldbody>
</mujoco>
"""

# An off-center tetrahedron verifies the compiled mesh pose and textured color.
MARKER = b"""\
v .10 -.26 0
v .70 -.26 0
v .20 .30 0
v .28 -.03 .55
vt .02 .02
vt .98 .02
vt .15 .98
vt .50 .50
f 1/1 3/3 2/2
f 1/1 2/2 4/4
f 2/2 3/3 4/4
f 3/3 1/1 4/4
"""


def test_quality_render_matches_fast_camera_and_brightness():
    width, height = 96, 64
    model = mujoco.MjModel.from_xml_string(SCENE, {"marker.obj": MARKER})
    data = mujoco.MjData(model)
    data.joint("mesh_slide").qpos[0] = .23
    mujoco.mj_forward(model, data)
    env = SimpleNamespace(model=model, data=data, scene={
        "render_mode": "fast", "cameras": {"top": {"width": width, "height": height}},
    })

    renderer = Renderer(env)
    try:
        fast = renderer.render("top")
        camera = renderer.specs()["top"]
    finally:
        renderer.close()
    quality = render_quality(env, "top", spp=16)

    assert quality.shape == fast.shape == (height, width, 3)
    assert quality.dtype == np.uint8
    assert quality.mean() > 10 and quality.std() > 8
    mean_quality = (quality @ [0.2126, 0.7152, 0.0722]).mean()
    mean_fast = (fast @ [0.2126, 0.7152, 0.0722]).mean()
    assert 0.5 * mean_fast < mean_quality < 1.6 * mean_fast, (mean_quality, mean_fast)

    # Look for each colored object at its projected, current world position in both tiers.
    for channel, name in enumerate(("red", "green", "blue")):
        xyz = data.geom_xpos[model.geom(name).id]
        camera_xyz = np.linalg.solve(camera["camera_to_world"], [*xyz, 1])[:3]
        projected = camera["intrinsics"] @ camera_xyz
        x, y = np.rint(projected[:2] / projected[2]).astype(int)
        for image in (fast, quality):
            color = image[y-2:y+3, x-2:x+3].mean(axis=(0, 1))
            assert color[channel] > np.delete(color, channel).max() + 15, (name, color)
