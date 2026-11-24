from pathlib import Path
from time import perf_counter

import pytest

mujoco = pytest.importorskip("mujoco")
import numpy as np
from PIL import Image

from rrl.sim.env import Env
from rrl.sim.recorder import Recorder, save_observation
from rrl.sim.render import Renderer


@pytest.fixture(scope="module")
def env():
    return Env(Path(__file__).resolve().parents[1] / "tasks" / "smoke_pick_v0")


def test_contact_changes_include_the_physics_step(env):
    env.reset("table_a")
    m, d = env.model, env.data
    box = m.body(env.task.target).id
    a = m.jnt_qposadr[m.body_jntadr[box]]
    other = next(k for k in env.task.half_extents if k != env.task.target)
    d.qpos[a:a+3] = d.xpos[m.body(other).id]
    d.qpos[a+2] += env.task.half_extents[other][2] + env.task.half_extents[env.task.target][2] + .006
    mujoco.mj_forward(m, d)
    rec = Recorder(env)
    pair = sorted((env.task.target, other))
    assert pair not in rec.sample(0)["contacts"]
    expected_steps = list(range(10, 61, 10))  # 50 Hz on the 2 ms physics grid
    recorded, first_contact = [], None
    for step in range(1, 61):
        env.step()
        frame = rec.sample(d.time)
        if frame:
            recorded.append(step)
            v = m.jnt_dofadr[m.body_jntadr[box]]
            np.testing.assert_allclose(frame["objects"][env.task.target]["lin_vel"], d.qvel[v:v+3], atol=1e-9)
        colliding = any({m.geom_bodyid[g] for g in c.geom} == {box, m.body(other).id}
                        for c in d.contact if c.dist <= 0 and c.efc_address >= 0)
        if colliding and first_contact is None:
            first_contact = step
            assert frame and pair in frame["contacts"]
    assert first_contact is not None and first_contact not in expected_steps
    assert set(expected_steps) <= set(recorded)


def test_bilateral_grasp_and_release_event_frames(env):
    env.reset("table_a")
    m, d = env.model, env.data
    obj = env.task.target
    box = m.body(obj).id
    joint = m.body_jntadr[box]
    arm = env.robot["arms"]["right"]
    tcp = m.body(arm["tcp"]).id
    grip = arm["gripper"]
    actuator = m.actuator(grip["actuator"]).id
    fingers = {m.body(name).id for name in arm["fingers"]}
    # The distal pad spans local finger X = 37..66 mm. Place the box over
    # this flat part, 20 mm in front of the TCP, in a temporary compliant fixture.
    a, v = m.jnt_qposadr[joint], m.jnt_dofadr[joint]
    placement = d.xpos[tcp] + .020 * d.xmat[tcp].reshape(3, 3)[:, 0]
    d.qpos[a:a+3] = placement
    d.qpos[a+3:a+7] = d.xquat[tcp]
    d.qvel[v:v+6] = 0
    mujoco.mj_forward(m, d)
    rec = Recorder(env)
    assert obj not in rec.sample(0)["holding"]
    held = False
    transitions = []
    for step in range(1, 701):
        if step == 1:
            d.ctrl[actuator] = grip["closed"]
        if step <= 400:
            d.xfrc_applied[box, :3] = (2000 * (placement - d.xpos[box]) - 12 * d.qvel[v:v+3]
                                        - m.body_mass[box] * m.opt.gravity)
        if step == 401:
            assert held, d.xpos[box].copy()
            d.xfrc_applied[box, :3] = 0
        if step == 501:
            assert held, d.xpos[box].copy()
            d.ctrl[actuator] = grip["open"]
        env.step()
        contacts = [{m.geom_bodyid[g] for g in c.geom} for c in d.contact
                    if c.dist <= 0 and c.efc_address >= 0]
        measured = all({finger, box} in contacts for finger in fingers)
        frame = rec.sample(d.time)
        if held != measured:
            assert frame and frame["sim_time"] == pytest.approx(d.time)
            assert (obj in frame["holding"]) == measured
            transitions.append((step, measured))
        held = measured
    print("holding transitions (s, held):", [(round(i * m.opt.timestep, 6), h) for i, h in transitions])
    assert transitions and transitions[0][1] and transitions[-1][0] >= 501 and not held
    assert transitions[0][0] % rec.period and transitions[-1][0] % rec.period


def test_basket_floor_touch_is_both_support_and_object_contact(env):
    env.reset("table_a")
    m, d = env.model, env.data
    box = m.body(env.task.target).id
    a = m.jnt_qposadr[m.body_jntadr[box]]
    floor = m.geom(env.scene["surfaces"]["basket_floor"]).id
    d.qpos[a:a+3] = d.geom_xpos[floor]
    d.qpos[a+2] += m.geom_size[floor, 2] + env.task.half_extents[env.task.target][2] + .002
    mujoco.mj_forward(m, d)
    rec = Recorder(env)
    for _ in range(70):
        env.step()
    contacts = rec.sample(d.time, force=True)["contacts"]
    for name in ("basket", "basket_floor"):
        assert sorted((env.task.target, name)) in contacts


def test_rgb_calibration_and_saved_input(env, tmp_path):
    env.reset("table_a")
    m, d = env.model, env.data
    r = Renderer(env)
    try:
        specs = r.specs()
        pictures = {}
        for name, camera in env.scene["cameras"].items():
            rgb = r.render(name)
            assert rgb.shape == (camera["height"], camera["width"], 3)
            assert rgb.dtype == np.uint8 and rgb.std() > 8
            print(f"{name} RGB {rgb.shape[1]}x{rgb.shape[0]} std={rgb.std():.3f}")
            pictures[name] = rgb
            spec = specs[name]
            body = m.body(spec["mount_body"]).id
            pose = np.eye(4)
            pose[:3, :3], pose[:3, 3] = d.xmat[body].reshape(3, 3), d.xpos[body]
            np.testing.assert_allclose(pose @ spec["camera_to_mount"], spec["camera_to_world"], atol=1e-9)
        observation = dict(instruction=env.task.instruction, images=pictures, specs=specs)
        logged = save_observation(observation, tmp_path, "images", 2)
        for name, ref in zip(logged["image_cameras"], logged["images"]):
            assert not Path(ref).is_absolute()
            np.testing.assert_array_equal(np.asarray(Image.open(tmp_path / ref)), pictures[name])
        # Check calibrated projection against RGB pixels whose color the target changes.
        box = m.body(env.task.target).id
        spec = specs["head"]
        in_camera = np.linalg.solve(spec["camera_to_world"], [*d.xpos[box], 1])
        assert in_camera[2] > 0
        uvz = spec["intrinsics"] @ in_camera[:3]
        u, v = np.rint(uvz[:2] / uvz[2]).astype(int)
        geoms = np.where(m.geom_bodyid == box)[0]
        original = m.geom_rgba[geoms].copy()
        try:
            m.geom_rgba[geoms] = [1, 0, 1, 1]
            marked = r.render("head")
            m.geom_rgba[geoms] = [0, 1, 0, 1]
            changed = np.abs(marked.astype(int) - r.render("head")).max(axis=2) > 40
            assert 0 <= u < spec["width"] and 0 <= v < spec["height"]
            assert changed[max(v-2, 0):v+3, max(u-2, 0):u+3].any(), (u, v)
        finally:
            m.geom_rgba[geoms] = original
    finally:
        r.close()


def test_fast_backends_interleaved_repeatability(env):
    env.reset("table_a")
    calibration = None
    for backend in ("filament", "osmesa"):
        renderer = Renderer(env, backend)
        try:
            specs = renderer.specs()
            if calibration is not None:
                assert specs == calibration
            calibration = specs
            images = {name: renderer.render(name) for name in specs}
            samples = {name: [] for name in specs}
            for _ in range(5):
                for name, initial in images.items():
                    start = perf_counter()
                    rgb = renderer.render(name)
                    samples[name].append((perf_counter() - start) * 1000)
                    assert rgb.shape == (specs[name]["height"], specs[name]["width"], 3)
                    assert rgb.dtype == np.uint8 and rgb.std() > 8
                    np.testing.assert_array_equal(rgb, initial)
            for name, times in samples.items():
                print(f"{backend} {name} median={np.median(times):.2f} ms/frame (5 warm frames)")
        finally:
            renderer.close()
