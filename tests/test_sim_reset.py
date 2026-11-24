import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("mujoco")
import numpy as np

from rrl.sim.env import Env, SimFault

TASK = Path(__file__).resolve().parents[1] / "tasks/smoke_pick_v0"


def test_reset_in_independent_processes():
    code = ("from rrl.sim.env import Env; import sys; "
            "print(Env(sys.argv[1]).reset('table_a'))")
    actual = [subprocess.check_output([sys.executable, "-c", code, str(TASK)], text=True)
              .strip().splitlines()[-1] for _ in range(2)]
    expected = json.loads((TASK / "init_states.json").read_text())["table_a"]["hash"]
    assert actual == [expected, expected]


def test_settled_objects_ready_pose_and_named_streams():
    env = Env(TASK)
    first = env.reset("table_a")
    a_xy = env.data.body("box_a").xpos[:2].copy()
    assert env.data.time == 0
    for name in ["box_a", "box_b"]:
        np.testing.assert_allclose(env.data.body(name).xpos[2], 0.63, atol=0.001)
        assert np.linalg.norm(env.data.joint(name + "_free").qvel[:3]) < 1e-3
    for arm in env.robot["arms"].values():
        x, y, z = env.data.body(arm["tcp"]).xpos
        assert x > 0.35 and abs(y) < 0.55 and z > 0.7
    env.rng("render").random(27)
    first_draw = env.rng("subject").random(4)
    assert env.reset("table_a") == first
    np.testing.assert_array_equal(env.rng("subject").random(4), first_draw)
    assert env.reset("table_b") != first
    assert np.linalg.norm(env.data.body("box_a").xpos[:2] - a_xy) > 1e-4


def test_tampered_hash_is_sim_fault(tmp_path):
    env = Env(TASK)
    manifest = json.loads(env.manifest_path.read_text())
    expected = manifest["table_a"]["hash"]
    manifest["table_a"]["hash"] = "0" * 64
    env.manifest_path = tmp_path / "init_states.json"
    env.manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(SimFault, match="hash mismatch") as fault:
        env.reset("table_a")
    assert fault.value.actual_hash == expected
