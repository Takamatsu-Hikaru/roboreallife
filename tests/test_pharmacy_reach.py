"""Shelf-normal approach and basket clearance with the episode's real arm controller."""

from pathlib import Path

import pytest

mujoco = pytest.importorskip("mujoco")
import numpy as np

from rrl.sim.control import Controller, _joint_ik
from rrl.sim.env import Env


def test_shelf_approaches_and_basket_release():
    env = Env(Path(__file__).resolve().parents[1]/"tasks/pharmacy_pick_v0")
    env.reset(next(iter(env.task.init_states)))
    m,d = env.model,env.data
    reach = env.scene["reachability"]
    arm = env.robot["arms"][reach["arm"]]
    limits = Controller(env,"ee_position").limits
    initial = d.qpos.copy()
    tcp = m.body(arm["tcp"]).id
    base = m.body(env.robot["base_body"]).id
    base_rotation = d.xmat[base].reshape(3,3).copy()
    base_quat_inv = d.xquat[base].copy()
    base_quat_inv[1:] *= -1
    max_pos = max_rot = 0.

    def command(world, quat):
        nonlocal max_pos,max_rot
        local_quat = np.empty(4)
        mujoco.mju_mulQuat(local_quat,base_quat_inv,quat)
        target = {"position":(base_rotation.T@(world-d.xpos[base])).tolist(),"quat":local_quat.tolist()}
        angles = _joint_ik(env,arm,target,limits)
        for joint, angle in angles.items():
            d.joint(joint).qpos[0] = angle
        mujoco.mj_forward(m,d)
        residual = np.empty(3)
        mujoco.mju_subQuat(residual,quat,d.xquat[tcp])
        pos,rot = np.linalg.norm(world-d.xpos[tcp]),np.linalg.norm(residual)
        assert pos < .005 and rot < .05, (world,pos,rot)
        max_pos,max_rot = max(max_pos,pos),max(max_rot,rot)
        for c in d.contact:
            a,b = c.geom
            a_robot,b_robot = m.body_rootid[m.geom_bodyid[[a,b]]] == base
            if a_robot != b_robot:
                assert c.dist >= -.001, (world,m.geom(a).name,m.geom(b).name,c.dist)

    layout = env.scene["layout"]
    half_z = env.task.half_extents[env.task.target][2]
    for slot in layout["slots"]:
        centre = np.asarray(slot)+[0,0,half_z]
        for degrees in (-layout["yaw_deg"],0,layout["yaw_deg"]):
            d.qpos[:] = initial
            mujoco.mj_forward(m,d)
            yaw = np.deg2rad(degrees)
            approach = np.array([np.cos(yaw),np.sin(yaw),0])
            quat = np.array([np.cos(yaw/2),0,0,np.sin(yaw/2)])
            command(centre-reach["pregrasp_offset_m"]*approach,quat)
            command(centre,quat)
    d.qpos[:] = initial
    mujoco.mj_forward(m,d)
    command(np.array(reach["release_world_m"]),np.array([1.,0,0,0]))
    print(f"{len(layout['slots'])} slots × 3 yaws × 2 poses + basket release; "
          f"max position {max_pos*1000:.3f} mm, orientation {max_rot:.6f} rad")
