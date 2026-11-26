"""Position commands for a fixed-base robot with direct joint position servos."""

from fractions import Fraction

import mujoco
import numpy as np

from rrl.schema import check, mapping, number, string, vector


def _cycles(duration, period):
    # Test the supplied decimal seconds, without rounding to the nearest tick.
    ratio = Fraction(str(number(duration, "duration_s"))) / Fraction(str(period))
    check(ratio > 0 and ratio.denominator == 1,
          f"duration_s must be a positive integer multiple of {period} s")
    return ratio.numerator


def _joint_ik(env, arm, action, limits, preset=None):
    """preset: body joint angles (e.g. waist) to assume while solving; they are not applied."""
    model, data = env.model, env.data
    base = model.body(env.robot["base_body"]).id
    tcp = model.body(arm["tcp"]).id
    base_rotation = data.xmat[base].reshape(3, 3)
    position = data.xpos[base] + base_rotation @ vector(action.get("position"), 3, "position")
    orientation = data.xquat[tcp].copy()
    if "quat" in action:
        quat = np.asarray(vector(action["quat"], 4, "quat"))
        norm = np.linalg.norm(quat)
        check(abs(norm - 1) < 1e-3, "quat must be a unit quaternion (wxyz)")
        mujoco.mju_mulQuat(orientation, data.xquat[base], quat / norm)

    joint_ids = [model.joint(name).id for name in arm["joints"]]
    qadr, dof = model.jnt_qposadr[joint_ids], model.jnt_dofadr[joint_ids]
    lower, upper = np.asarray([limits[name] for name in arm["joints"]]).T
    scratch = mujoco.MjData(model)
    scratch.qpos[:] = data.qpos
    for name, angle in (preset or {}).items():
        scratch.qpos[model.jnt_qposadr[model.joint(name).id]] = np.clip(angle, *limits[name])
    jac = np.empty((6, model.nv))
    local_rot_error = np.empty(3)
    rng = env.rng("ik")
    damping = 0.0004 * np.eye(6)

    def solve(iterations=150):
        for _ in range(iterations):
            mujoco.mj_kinematics(model, scratch)
            mujoco.mj_comPos(model, scratch)
            delta = position - scratch.xpos[tcp]
            mujoco.mju_subQuat(local_rot_error, orientation, scratch.xquat[tcp])
            if np.linalg.norm(delta) < 0.0003 and np.linalg.norm(local_rot_error) < 0.002:
                return scratch.qpos[qadr].copy()
            # mj_jacBody uses world-frame angular velocities; mju_subQuat uses local axes.
            rot_error = scratch.xmat[tcp].reshape(3, 3) @ local_rot_error
            mujoco.mj_jacBody(model, scratch, jac[:3], jac[3:], tcp)
            J = jac[:, dof]
            step = J.T @ np.linalg.solve(J @ J.T + damping, np.r_[delta, rot_error])
            proposal = scratch.qpos[qadr] + np.clip(step, -0.15, 0.15)
            scratch.qpos[qadr] = np.clip(proposal, lower, upper)
        return None

    start = scratch.qpos[qadr].copy()
    found = solve()
    if found is not None:
        return dict(zip(arm["joints"], found.tolist()))
    # The current posture did not converge in 150 steps. Keep looking on the arm's present branch
    # first (longer, then from postures jittered around the current one), then from five random
    # restarts, and keep the solution nearest the current joints. Returning the first random restart
    # flipped the elbow on a 4 cm move and swung the hand through 1.8 m (H1 L4 r4).
    candidates = []
    scratch.qpos[qadr] = start
    if (found := solve(450)) is not None:
        candidates.append(found)
    for _ in range(4):
        scratch.qpos[qadr] = np.clip(start + rng.normal(0., .2, len(start)), lower, upper)
        if (found := solve()) is not None:
            candidates.append(found)
    for _ in range(5):
        scratch.qpos[qadr] = rng.uniform(lower, upper)
        if (found := solve()) is not None:
            candidates.append(found)
    if candidates:
        best = min(candidates, key=lambda q: np.abs(q - start).max())
        return dict(zip(arm["joints"], best.tolist()))
    # Fallback, reached only when all of the above failed: seed from the robot's ready pose, the scene's initial arm
    # pose and more random poses, and keep the solution closest to the current joint angles. A
    # reachable target far from the current posture (e.g. right after a waist turn) otherwise
    # fails or succeeds by luck of the random restarts.
    initial = env.scene.get("initial_joints", {})
    seeds = [np.asarray(arm["ready"], float), np.array([initial.get(j, r) for j, r in zip(arm["joints"], arm["ready"])])]
    fallback = env.rng("ik_fallback")
    seeds += [fallback.uniform(lower, upper) for _ in range(24)]
    best = None
    for seed in seeds:
        scratch.qpos[qadr] = np.clip(seed, lower, upper)
        found = solve()
        if found is not None and (best is None or np.abs(found - start).max() < np.abs(best - start).max()):
            best = found
    if best is not None:
        return dict(zip(arm["joints"], best.tolist()))
    raise ValueError("IK failed: TCP target pose was not reached within joint limits")


class Controller:
    def __init__(self, env, mode):
        check(mode in ("joint_position", "ee_position"), f"unsupported control mode {mode}")
        self.env, self.mode = env, mode
        self.period = env.scene["control_period_s"]
        self.substeps = _cycles(self.period, env.model.opt.timestep)
        self.arms = env.robot["arms"]
        model = env.model
        self.grip = {side: arm["gripper"] for side, arm in self.arms.items()}
        gripper_ids = {model.actuator(g["actuator"]).id for g in self.grip.values()}
        self.aids, self.limits = {}, {}
        root = model.body_rootid[model.body(env.robot["base_body"]).id]
        for aid, joint in enumerate(model.actuator_trnid[:, 0]):
            if aid in gripper_ids or model.actuator_trntype[aid] != mujoco.mjtTrn.mjTRN_JOINT:
                continue
            if model.body_rootid[model.jnt_bodyid[joint]] != root:
                continue
            name = model.joint(int(joint)).name
            self.aids[name] = aid
            lo, hi = model.actuator_ctrlrange[aid]
            jlo, jhi = model.jnt_range[joint]
            self.limits[name] = [float(max(lo, jlo)), float(min(hi, jhi))]

    def spec(self):
        # ee_position actions are in the base body's frame; cameras report camera_to_world. The base
        # pose links the two, so a program that locates something in an image can command the hand.
        base = self.env.data.body(self.env.robot["base_body"])
        base_to_world = np.eye(4)
        base_to_world[:3, :3] = base.xmat.reshape(3, 3)
        base_to_world[:3, 3] = base.xpos
        return {"control_mode": self.mode, "control_period_s": self.period,
                "base_body": self.env.robot["base_body"], "base_to_world": base_to_world.tolist(),
                "joint_limits": {n: bounds.copy() for n, bounds in self.limits.items()},
                "arms": {s: {"joints": list(a["joints"]), "tcp": a["tcp"]} for s, a in self.arms.items()}}

    def proprioception(self):
        model, data = self.env.model, self.env.data
        grippers = {}
        for side, g in self.grip.items():
            joint = model.actuator(g["actuator"]).trnid[0]
            angle = data.qpos[model.jnt_qposadr[joint]]
            grippers[side] = float(np.clip((angle - g["open"]) / (g["closed"] - g["open"]), 0, 1))
        return {"joints": {n: float(data.joint(n).qpos[0]) for n in self.aids}, "grippers": grippers}

    def _prepare(self, action):
        # ee_position may also set body joints (head, waist, legs) directly; arm joints there go
        # through hand pose targets only, so the two tracks stay distinct.
        allowed = {"joints"} if self.mode == "joint_position" else {"arm", "position", "quat", "arms", "joints"}
        check(action.keys() <= allowed | {"duration_s", "grippers"}, "unexpected action field for control mode")
        check(not ("arms" in action and action.keys() & {"arm", "position", "quat"}),
              "use either arm/position/quat for one arm or arms for several, not both")
        steps = _cycles(action.get("duration_s"), self.period) * self.substeps
        target = self.env.data.ctrl.copy()
        clipped = {}

        def bound(name, value, limits):
            value = number(value, name)
            bounded = float(np.clip(value, *limits))
            if value != bounded:
                clipped[name] = bounded
            return bounded

        for side, value in mapping(action.get("grippers", {}), "grippers").items():
            check(side in self.grip, f"unknown gripper {side}")
            g = self.grip[side]
            fraction = bound(f"grippers.{side}", value, [0, 1])
            target[self.env.model.actuator(g["actuator"]).id] = g["open"] + fraction * (g["closed"] - g["open"])
        body = {}
        if self.mode == "ee_position" and "joints" in action:
            body = dict(mapping(action["joints"], "joints"))
            arm_joints = {j for arm in self.arms.values() for j in arm["joints"]}
            check(not body.keys() & arm_joints, "ee_position: move arms with position targets, not joint angles")
            for name in body:
                check(name in self.aids, f"unknown joint {name}")
                number(body[name], name)
        # Hand targets are solved with the body already in its commanded pose (e.g. waist turned),
        # so the hand arrives where asked once the whole move has finished.
        preset = body
        if self.mode == "joint_position" or not action.keys() & {"arm", "position", "quat", "arms"}:
            joints = dict(mapping(action.get("joints", {}), "joints"))
        elif "arms" in action:
            # Several arms in one action: each chain is solved on its own, then all joints share
            # one interpolation clock in execute(), so the hands start and arrive together.
            targets = mapping(action["arms"], "arms")
            check(targets, "arms must name at least one arm")
            joints = {}
            for side in sorted(targets):
                check(side in self.arms, f"unknown arm {side}")
                pose = mapping(targets[side], f"arms.{side}")
                check(pose.keys() <= {"position", "quat"} and "position" in pose,
                      f"arms.{side} takes position and optional quat")
                joints.update(_joint_ik(self.env, self.arms[side], pose, self.limits, preset))
        else:
            side = string(action.get("arm"), "arm")
            check(side in self.arms, f"unknown arm {side}")
            joints = _joint_ik(self.env, self.arms[side], action, self.limits, preset)
        if self.mode == "ee_position":
            joints.update(body)
        for name, value in joints.items():
            check(name in self.aids, f"unknown joint {name}")
            target[self.aids[name]] = bound(name, value, self.limits[name])
        aids = np.array([self.aids[name] for name in joints], dtype=int)
        return target, steps, clipped, aids

    def execute(self, action, after_step=None):
        """Reject atomically. The callback can stop a chunk at any physics tick."""
        try:
            mapping(action, "action")
            if action.get("done") is True and len(action) == 1:
                return {"ok": True, "done": True, "clipped": {}}
            target, steps, clipped, aids = self._prepare(action)
        except (ValueError, OverflowError) as exc:
            return {"ok": False, "done": False, "clipped": {}, "error": str(exc)}
        model, data = self.env.model, self.env.data
        joints = model.actuator_trnid[aids, 0]
        start = data.qpos[model.jnt_qposadr[joints]].copy()
        dofs = model.jnt_dofadr[joints]
        gains = model.actuator_gainprm[aids, 0]
        bounds = model.actuator_ctrlrange[aids].T
        data.ctrl[:] = target  # Gripper commands use the model's force-limited servos.
        for i in range(steps):
            alpha = (i + 1) / steps
            reference = start + alpha * (target[aids] - start)
            # A direct position servo generates kp*(ctrl-q). Offset its setpoint
            # by gravity/Coriolis torque divided by kp, retaining motor limits.
            bias = data.qfrc_bias[dofs] / gains
            data.ctrl[aids] = np.clip(reference + bias, *bounds)
            self.env.step()
            if after_step and after_step():
                break
        return {"ok": True, "done": False, "clipped": clipped}
