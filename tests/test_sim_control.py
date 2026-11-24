from pathlib import Path

import pytest

mujoco = pytest.importorskip("mujoco")
import numpy as np

from rrl.sim.control import Controller
from rrl.sim.env import Env


@pytest.fixture(scope="module")
def scene():
    return Env(Path(__file__).resolve().parents[1] / "tasks" / "smoke_pick_v0")


@pytest.fixture
def env(scene):
    scene.reset("table_a")
    return scene


def test_joint_targets_and_timing(env):
    ctrl = Controller(env, "joint_position")
    limits = ctrl.spec()["joint_limits"]
    q0 = ctrl.proprioception()["joints"]
    assert len(q0) == 21
    targets = {}
    for name, (lo, hi) in limits.items():
        q = q0[name]
        targets[name] = q + (0.07 if q < (lo + hi) / 2 else -0.07)
    samples = []
    result = ctrl.execute({"duration_s": 2., "joints": targets, "grippers": {"left": 1.}},
                          lambda: samples.append(env.data.time))
    assert result == {"ok": True, "done": False, "clipped": {}}
    assert samples[-1] == pytest.approx(2.)
    assert len(samples) == round(2. / env.model.opt.timestep)
    q1 = ctrl.proprioception()["joints"]
    errors = {n: abs(q1[n] - target) for n, target in targets.items()}
    print(f"21 joint targets: maximum tracking error {max(errors.values()):.6f} rad")
    assert max(errors.values()) < 0.01, errors
    gripper = env.robot["arms"]["left"]["gripper"]
    assert env.data.actuator(gripper["actuator"]).ctrl[0] == pytest.approx(gripper["closed"])
    assert ctrl.proprioception()["grippers"]["left"] > 0.95


def test_rejection_clipping_and_done(env):
    ctrl = Controller(env, "joint_position")
    name = env.robot["arms"]["right"]["joints"][-1]
    q0, u0 = env.data.qpos.copy(), env.data.ctrl.copy()
    for bad in ({"duration_s": 0.031}, {"duration_s": -0.02}, {"duration_s": 0},
                {"duration_s": 1, "grippers": {"left": 1}, "joints": {"bad": 0}},
                {"done": 1}, {"done": True, "duration_s": 1}):
        result = ctrl.execute(bad)
        assert not result["ok"] and result["error"]
    for mode in ("joint_position", "ee_position"):
        assert Controller(env, mode).execute({"done": True})["done"]
    assert env.data.time == 0
    np.testing.assert_array_equal(q0, env.data.qpos)
    np.testing.assert_array_equal(u0, env.data.ctrl)
    hi = ctrl.spec()["joint_limits"][name][1]
    biases = []
    aid = ctrl.aids[name]
    dof = env.model.jnt_dofadr[env.model.joint(name).id]
    result = ctrl.execute({"duration_s": 0.02, "joints": {name: 15}, "grippers": {"right": -8}},
                          lambda: biases.append(env.data.qfrc_bias[dof]))
    assert result["ok"] and result["clipped"] == {name: hi, "grippers.right": 0.}
    # The servo command for the clipped joint goal also includes feedforward.
    expected = np.clip(hi + biases[-2] / env.model.actuator_gainprm[aid, 0], *env.model.actuator_ctrlrange[aid])
    assert env.data.ctrl[aid] == pytest.approx(expected)


@pytest.mark.parametrize("explicit_quat", [False, True])
def test_ee_position_and_orientation(env, explicit_quat):
    ctrl = Controller(env, "ee_position")
    model, data = env.model, env.data
    arm = env.robot["arms"]["right"]
    tcp = model.body(arm["tcp"]).id
    base = model.body(env.robot["base_body"]).id
    goal = data.xpos[tcp] + [0.015, 0., 0.01]
    goal_quat = data.xquat[tcp].copy()
    if explicit_quat:
        # FK of a nearby joint pose gives a known reachable, rotated target.
        example = mujoco.MjData(model)
        example.qpos[:] = data.qpos
        example.joint(arm["joints"][-2]).qpos[0] += 0.1
        mujoco.mj_kinematics(model, example)
        goal, goal_quat = example.xpos[tcp].copy(), example.xquat[tcp].copy()
    position = data.xmat[base].reshape(3, 3).T @ (goal - data.xpos[base])
    action = {"arm": "right", "position": position.tolist(), "duration_s": 2.}
    if explicit_quat:
        base_inverse = data.xquat[base].copy()
        base_inverse[1:] *= -1
        quat = np.empty(4)
        mujoco.mju_mulQuat(quat, base_inverse, goal_quat)
        action["quat"] = quat.tolist()
    result = ctrl.execute(action)
    assert result["ok"], result
    pos_error = np.linalg.norm(data.xpos[tcp] - goal)
    rot_error = np.empty(3)
    mujoco.mju_subQuat(rot_error, goal_quat, data.xquat[tcp])
    print(f"TCP error {pos_error * 1000:.3f} mm, {np.linalg.norm(rot_error):.5f} rad")
    assert pos_error < 0.005 and np.linalg.norm(rot_error) < 0.015


def test_unreachable_ik_is_atomic(env):
    ctrl = Controller(env, "ee_position")
    q0, u0 = env.data.qpos.copy(), env.data.ctrl.copy()
    result = ctrl.execute({"arm": "left", "position": [9., 9., 9.], "duration_s": 1.,
                           "grippers": {"right": 1}})
    assert not result["ok"] and "IK failed" in result["error"]
    assert env.data.time == 0
    np.testing.assert_array_equal(q0, env.data.qpos)
    np.testing.assert_array_equal(u0, env.data.ctrl)


def _base_frame(env, world):
    base = env.model.body(env.robot["base_body"]).id
    return (env.data.xmat[base].reshape(3, 3).T @ (world - env.data.xpos[base])).tolist()


def test_two_arms_move_together(env):
    ctrl = Controller(env, "ee_position")
    model, data = env.model, env.data
    tcps = {side: model.body(env.robot["arms"][side]["tcp"]).id for side in ("left", "right")}
    start = {side: data.xpos[t].copy() for side, t in tcps.items()}
    goal = {side: start[side] + [0.02, 0., 0.03] for side in tcps}
    progress = {side: [] for side in tcps}

    def sample():
        for side, t in tcps.items():
            progress[side].append(np.linalg.norm(data.xpos[t] - start[side]) / np.linalg.norm(goal[side] - start[side]))

    result = ctrl.execute({"arms": {side: {"position": _base_frame(env, goal[side])} for side in tcps},
                           "grippers": {"left": 1, "right": 1}, "duration_s": 2.}, sample)
    assert result["ok"], result
    for side, t in tcps.items():
        assert np.linalg.norm(data.xpos[t] - goal[side]) < 0.005
    # Both hands share one clock: at the midpoint each is roughly halfway, never one before the other.
    half = len(progress["left"]) // 2
    print(f"midpoint progress left {progress['left'][half]:.2f} right {progress['right'][half]:.2f}")
    assert abs(progress["left"][half] - progress["right"][half]) < 0.15
    assert 0.3 < progress["left"][half] < 0.7


def test_two_arm_action_is_atomic_and_unambiguous(env):
    ctrl = Controller(env, "ee_position")
    right = env.model.body(env.robot["arms"]["right"]["tcp"]).id
    reachable = _base_frame(env, env.data.xpos[right] + [0.01, 0., 0.])
    q0, u0 = env.data.qpos.copy(), env.data.ctrl.copy()
    for bad in ({"arms": {"right": {"position": reachable}, "left": {"position": [9., 9., 9.]}}, "duration_s": 1.},
                {"arms": {"right": {"position": reachable}}, "arm": "right", "duration_s": 1.},
                {"arms": {"right": {"quat": [1, 0, 0, 0]}}, "duration_s": 1.},
                {"arms": {"middle": {"position": reachable}}, "duration_s": 1.},
                {"arms": {}, "duration_s": 1.}):
        result = ctrl.execute(bad)
        assert not result["ok"] and result["error"], bad
    assert env.data.time == 0
    np.testing.assert_array_equal(q0, env.data.qpos)
    np.testing.assert_array_equal(u0, env.data.ctrl)


def test_ee_action_can_turn_the_waist_and_still_reach_the_hand_target(env):
    """The hand target is solved for the commanded waist angle, so it is met after the turn."""
    ctrl = Controller(env, "ee_position")
    model, data = env.model, env.data
    tcp = model.body(env.robot["arms"]["right"]["tcp"]).id
    # A reachable goal for the turned body: forward kinematics with the waist at -0.6 rad.
    example = mujoco.MjData(model)
    example.qpos[:] = data.qpos
    example.joint("leg_joint4").qpos[0] = -0.6
    mujoco.mj_kinematics(model, example)
    goal = example.xpos[tcp] + [0., 0., 0.02]
    result = ctrl.execute({"joints": {"leg_joint4": -0.6, "head_joint1": -0.3}, "arm": "right",
                           "position": _base_frame(env, goal), "duration_s": 2.})
    assert result["ok"], result
    lag = abs(ctrl.proprioception()["joints"]["leg_joint4"] + 0.6)
    # The waist servo (kv/kp = 0.1 s) trails a moving setpoint by speed x 0.1 s, like a real
    # servo; it settles once the setpoint stops.
    assert ctrl.execute({"duration_s": .4})["ok"]
    q = ctrl.proprioception()["joints"]
    print(f"lag at end of move {lag:.3f} rad;", end=" ")
    print(f"waist {q['leg_joint4']:.3f}, head {q['head_joint1']:.3f}, TCP error {np.linalg.norm(data.xpos[tcp] - goal) * 1000:.2f} mm")
    assert abs(q["leg_joint4"] + 0.6) < 0.02 and abs(q["head_joint1"] + 0.3) < 0.02
    assert np.linalg.norm(data.xpos[tcp] - goal) < 0.006


def test_ee_action_rejects_arm_joint_angles(env):
    ctrl = Controller(env, "ee_position")
    q0 = env.data.qpos.copy()
    result = ctrl.execute({"joints": {"right_arm_joint1": 0.1}, "duration_s": .2})
    assert not result["ok"] and "position targets" in result["error"]
    np.testing.assert_array_equal(q0, env.data.qpos)
    assert ctrl.execute({"joints": {"head_joint2": 0.2}, "duration_s": .4})["ok"]


def test_ee_gripper_only_action_keeps_the_arms(env):
    ctrl = Controller(env, "ee_position")
    q0 = ctrl.proprioception()["joints"]
    # The gripper servo is force-limited, so a full close takes most of a second.
    result = ctrl.execute({"grippers": {"right": 1}, "duration_s": 1.})
    assert result["ok"], result
    q1 = ctrl.proprioception()["joints"]
    closed = ctrl.proprioception()["grippers"]["right"]
    print(f"arm drift {max(abs(q1[n] - q0[n]) for n in q0):.5f} rad, right gripper closed {closed:.3f}")
    assert max(abs(q1[n] - q0[n]) for n in q0) < 0.01
    assert closed > 0.9


def test_ee_idle_advances_time_without_a_servo_command(env):
    before = env.data.ctrl.copy()
    feedback = Controller(env, "ee_position").execute({"duration_s": .02})
    assert feedback["ok"] and env.data.time == pytest.approx(.02)
    np.testing.assert_array_equal(env.data.ctrl, before)
