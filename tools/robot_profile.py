"""Inspect a model or check a robot profile against the RRL position-control interface."""

import argparse
import json
from pathlib import Path

import mujoco
import numpy as np

from rrl.schema import check, mapping, number, string, strings, vector
from rrl.sim.robot import model_path, mount_cameras, read_profile
from rrl.sim.scene import Scene


SCALAR_JOINTS = (int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE))


def position_servos(model):
    """Return joint/actuator names for the direct unit-gear servos used by Controller."""
    servos = {}
    for i, (joint, _) in enumerate(model.actuator_trnid):
        if model.actuator_trntype[i] != mujoco.mjtTrn.mjTRN_JOINT:
            continue
        if model.jnt_type[joint] not in SCALAR_JOINTS or not np.isclose(model.actuator_gear[i, 0], 1):
            continue
        kp = model.actuator_gainprm[i, 0]
        if (model.actuator_dyntype[i] == mujoco.mjtDyn.mjDYN_NONE
                and model.actuator_gaintype[i] == mujoco.mjtGain.mjGAIN_FIXED
                and model.actuator_biastype[i] == mujoco.mjtBias.mjBIAS_AFFINE
                and kp > 0 and np.isclose(model.actuator_biasprm[i, 1], -kp)):
            servos.setdefault(model.joint(int(joint)).name, []).append(model.actuator(i).name)
    return servos


def check_profile(model, profile, cameras):
    base = model.body(profile["base_body"])
    root = model.body_rootid[base.id]
    robot_joints = model.body_rootid[model.jnt_bodyid] == root
    check(not np.any(robot_joints & (model.jnt_type == int(mujoco.mjtJoint.mjJNT_FREE))),
          "robot has a floating base; this interface expects a fixed base")
    servos = position_servos(model)
    assigned = set()
    arms = {}
    for name, arm in profile["arms"].items():
        label = f"arms.{name}"
        arm = mapping(arm, label)
        names = strings(arm.get("joints"), f"{label}.joints")
        check(bool(names) and len(set(names)) == len(names), f"{label}.joints: expected distinct joints")
        check(not assigned.intersection(names), f"{label}.joints: an arm joint is mapped more than once")
        assigned.update(names)
        ready = vector(arm.get("ready"), len(names), f"{label}.ready")
        for joint_name, angle in zip(names, ready, strict=True):
            joint = model.joint(joint_name)
            check(model.body_rootid[joint.bodyid[0]] == root, f"{joint_name}: outside the robot kinematic tree")
            check(len(servos.get(joint_name, ())) == 1, f"{joint_name}: expected one direct position servo")
            if joint.limited[0]:
                check(joint.range[0] <= angle <= joint.range[1], f"{joint_name}: ready pose outside joint limits")
        tcp = string(arm.get("tcp"), f"{label}.tcp")
        tcp_body = model.body(tcp).id
        ancestors = set()
        while tcp_body:
            ancestors.add(tcp_body)
            tcp_body = int(model.body_parentid[tcp_body])
        check(all(model.joint(joint).bodyid[0] in ancestors for joint in names),
              f"{tcp}: TCP must descend from the mapped arm joints")
        gripper = mapping(arm.get("gripper"), f"{label}.gripper")
        drive = string(gripper.get("actuator"), f"{label}.gripper.actuator")
        actuator = model.actuator(drive)
        check(actuator.trntype[0] == mujoco.mjtTrn.mjTRN_JOINT, f"{drive}: expected a joint servo")
        gripper_joint = model.joint(int(actuator.trnid[0])).name
        check(servos.get(gripper_joint) == [drive], f"{drive}: expected one direct position servo for the gripper")
        stop = [number(gripper.get(key), f"{label}.gripper.{key}") for key in ("open", "closed")]
        check(stop[0] != stop[1], f"{drive}: gripper travel must be nonzero")
        if actuator.ctrllimited[0]:
            check(all(actuator.ctrlrange[0] <= limit <= actuator.ctrlrange[1] for limit in stop),
                  f"{drive}: gripper positions outside actuator limits")
        if "jaws" in arm:
            jaws = arm["jaws"]
        else:
            jaws = [[finger] for finger in strings(arm.get("fingers"), f"{label}.fingers")]
        check(isinstance(jaws, list) and len(jaws) == 2, f"{label}: expected two contact groups")
        jaw_bodies = []
        for jaw in jaws:
            bodies = strings(jaw, f"{label}.jaws")
            check(bool(bodies), f"{label}: jaw contact group is empty")
            check(all(model.body_rootid[model.body(body).id] == root for body in bodies),
                  f"{label}: jaw outside the robot kinematic tree")
            jaw_bodies.append(set(bodies))
        check(jaw_bodies[0].isdisjoint(jaw_bodies[1]), f"{label}: jaw groups share a contact body")
        arms[name] = {"joints": names, "tcp": tcp, "gripper": drive}
    check(bool(arms), "expected at least one mapped arm")
    for name in cameras:
        model.camera(name)
    return {"base_body": base.name, "arms": arms, "cameras": list(cameras)}


def inspect_model(model):
    return {
        "nq": model.nq,
        "nv": model.nv,
        "nu": model.nu,
        "free_joints": [model.joint(i).name for i in range(model.njnt)
                        if model.jnt_type[i] == mujoco.mjtJoint.mjJNT_FREE],
        "position_servos": position_servos(model),
        "bodies": [model.body(i).name for i in range(1, model.nbody) if model.body(i).name],
        "cameras": [model.camera(i).name for i in range(model.ncam)],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--profile", type=Path, help="compile and check a robot YAML with its mounted cameras")
    commands.add_argument("--task", type=Path, help="compile a normal task and check the assembled robot interface")
    commands.add_argument("--model", type=Path, help="inspect a standalone MJCF/URDF usable by MuJoCo")
    args = parser.parse_args()
    try:
        if args.model:
            report = inspect_model(mujoco.MjSpec.from_file(str(args.model)).compile())
        elif args.task:
            scene = Scene(args.task)
            report = check_profile(scene.model, scene.robot, scene.scene["cameras"])
        else:
            profile, _ = read_profile(args.profile)
            spec = mujoco.MjSpec.from_file(str(model_path(profile)))
            mount_cameras(spec, profile, dict.fromkeys(profile["cameras"], {}))
            report = check_profile(spec.compile(), profile, profile["cameras"])
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
