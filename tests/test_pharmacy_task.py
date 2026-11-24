"""Acceptance through the published task package, reset and episode entry points."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

mujoco = pytest.importorskip("mujoco")
import numpy as np
from PIL import Image

from rrl.judge import judge
from rrl.sim.env import Env
from rrl.sim.recorder import Recorder
from rrl.trace import Trace, read_trace

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / "tasks/pharmacy_pick_v0"


def frame_verdict(env, state):
    task = env.task
    frame = Recorder(env).sample(0, force=True)
    header = dict(task_id=task.id, task_version=task.version, episode_id=state,
                  init_state=state, init_state_hash=task.init_states[state], control_mode="ee_position")
    return frame, judge(task, Trace(header, [frame], []))


def test_all_starts_replay_in_two_processes_and_stay_on_shelves():
    env = Env(TASK)
    task = env.task
    manifest = json.loads(env.manifest_path.read_text())
    layout = env.scene["layout"]
    slots = np.asarray(layout["slots"])
    assert len(manifest) == len(task.init_states) == len(set(task.init_states.values())) == 20
    assert task.target in layout["objects"] and len(layout["objects"]) >= 5
    occupied = set()
    maximum_penetration = maximum_drift = 0.
    model, data = env.model, env.data
    monitored = {model.body(name).id for name in task.half_extents}
    supports = {model.body(name).id: model.geom(geom).id for name, geom in
                (env.scene["stock_supports"] | {"basket": "cart_top"}).items()}
    for state, expected in task.init_states.items():
        assert env.reset(state) == expected == manifest[state]["hash"]
        frame, verdict = frame_verdict(env, state)
        assert not verdict["success_at_end"] and verdict["stage_reached"] == 0
        assert not verdict["conditions"]["inside"]["at_end"]
        for obj, body in frame["objects"].items():
            initial = manifest[state]["objects"][obj]
            drift = np.linalg.norm(np.asarray(body["pos"]) - initial[:3])
            maximum_drift = max(maximum_drift, drift)
            assert drift < 0.003, (state, obj, drift)
            assert np.linalg.norm(body["lin_vel"]) < .005, (state, obj)
        slot_ids = set()
        for obj in layout["objects"]:
            pose = manifest[state]["objects"][obj]
            distances = np.linalg.norm(slots[:, :2] - pose[:2], axis=1)
            slot = int(distances.argmin())
            assert distances[slot] < 1e-8 and slot not in slot_ids
            assert abs(pose[2] - slots[slot, 2] - task.half_extents[obj][2]) < 1e-7
            yaw = 2 * np.arctan2(pose[6], pose[3])
            assert abs(yaw) <= np.deg2rad(5) + 1e-8
            slot_ids.add(slot)
            if obj == task.target:
                occupied.add(slot)
        supported = set()
        for contact in data.contact:
            a, b = model.geom_bodyid[contact.geom]
            if a in monitored or b in monitored:
                maximum_penetration = max(maximum_penetration, -contact.dist)
                # A load-bearing plane or box supports each movable article.
                if contact.efc_address >= 0 and abs(contact.frame[2]) > .95:
                    body, plane = ((b, contact.geom[0]) if contact.frame[2] > 0
                                   else (a, contact.geom[1]))
                    if supports.get(body) == plane:
                        supported.add(int(body))
        assert monitored <= supported, (state, monitored - supported)
    assert maximum_penetration < .001
    assert occupied == set(range(len(slots)))
    code = ("from rrl.sim.env import Env; import json,sys; e=Env(sys.argv[1]); "
            "print(json.dumps({i:e.reset(i) for i in e.task.init_states}))")
    other = subprocess.check_output([sys.executable, "-c", code, str(TASK)], text=True)
    assert json.loads(other.strip().splitlines()[-1]) == task.init_states
    print(f"20 reset digests match in both processes; target visited {len(occupied)} slots; "
          f"max penetration {maximum_penetration*1000:.3f} mm, drift {maximum_drift*1000:.3f} mm")


def test_physical_basket_floor_accepts_a_settled_carton():
    env = Env(TASK)
    state = next(iter(env.task.init_states))
    env.reset(state)
    task = env.task
    inner = task.regions["basket_inner"]
    point = (np.asarray(inner["min"]) + inner["max"]) / 2
    point[2] = inner["max"][2] + task.half_extents[task.target][2] + .01
    joint = env.model.body(task.target).jntadr[0]
    start = env.model.jnt_qposadr[joint]
    env.data.qpos[start:start+7] = [*point, 1, 0, 0, 0]
    for _ in range(round(1 / env.model.opt.timestep)):
        env.step()
    _, verdict = frame_verdict(env, state)
    for name in ("inside", "supported", "released", "settled"):
        assert verdict["conditions"][name]["at_end"], name
    assert not verdict["conditions"]["carried"]["ever"]


def test_noop_exhausts_decisions_with_complete_images(tmp_path):
    state = "shelf_01"
    proc = subprocess.run([sys.executable, "-m", "rrl", "run", "--task", str(TASK),
                           "--subject", "noop", "--init-state", state, "--repeat", "0",
                           "-o", str(tmp_path)], cwd=ROOT, text=True, capture_output=True, check=True)
    result = json.loads(proc.stdout)
    path = Path(result["trace"])
    trace = read_trace(path)
    assert trace.header["versions"]["render_backend"] == "filament"
    replay = subprocess.check_output([sys.executable, "-m", "rrl", "judge", str(path)], cwd=ROOT)
    verdict = json.loads(replay)
    assert verdict == result["verdict"]
    assert verdict["valid"] and not verdict["success"] and verdict["stage_reached"] == 0
    assert verdict["budget_limits"] == ["max_decisions"] and verdict["reason"] == "budget_exhausted"
    assert len(trace.decisions) == 60 and trace.frames[-1]["sim_time"] == pytest.approx(1.2)
    sizes = {"head": (640, 480), "right_wrist": (320, 240)}
    refs = []
    for row in trace.decisions:
        snapshot = row["input"]
        assert set(snapshot["image_cameras"]) == sizes.keys()
        for name, ref in zip(snapshot["image_cameras"], snapshot["images"], strict=True):
            with Image.open(path.parent / ref) as image:
                assert image.size == sizes[name] and np.asarray(image).std() > 8
            refs.append(ref)
    assert len(set(refs)) == 120
    print(f"{path}: {len(trace.frames)} frames, 60 decisions, 120 verified PNGs, {trace.end}")
