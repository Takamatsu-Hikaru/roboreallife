"""Manifest replay, independent random streams and single-step physics."""

import hashlib
import json

import mujoco
import numpy as np

from .scene import Scene


class SimFault(RuntimeError):
    def __init__(self, message, actual_hash=None):
        super().__init__(message)
        self.actual_hash = actual_hash


def random_stream(seed, tag):
    digest = hashlib.sha256(f"{seed}:{tag}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest, "big"))


# Disjoint components of the complete MuJoCo integration state. Free-body
# positions and quaternions are part of qpos. Auxiliary state includes warmstarts.
STATE = mujoco.mjtState
PARTS = {"qpos": STATE.mjSTATE_QPOS, "qvel": STATE.mjSTATE_QVEL, "ctrl": STATE.mjSTATE_CTRL}
PARTS["aux"] = int(STATE.mjSTATE_INTEGRATION) ^ sum(map(int, PARTS.values()))


class Env(Scene):
    def __init__(self, task_dir, *, task=None):
        super().__init__(task_dir, task=task)
        self.data = mujoco.MjData(self.model)
        self.manifest_path = self.directory / self.scene["manifest"]

    def rng(self, tag):
        if tag not in self.streams:
            self.streams[tag] = random_stream(self.seed, tag)
        return self.streams[tag]

    def _state(self, mask):
        values = np.empty(mujoco.mj_stateSize(self.model, mask))
        mujoco.mj_getState(self.model, self.data, values, mask)
        return values

    def _objects(self):
        return {name: np.r_[self.data.body(name).xpos, self.data.body(name).xquat].tolist()
                for name in self.task.half_extents}

    def step(self):
        mujoco.mj_step(self.model, self.data)
        # mj_step integrates qpos last. Refresh contacts and poses at the new time.
        mujoco.mj_forward(self.model, self.data)
        warnings = self.data.warning.number
        if (warnings[int(mujoco.mjtWarning.mjWARN_BADQPOS):].any()
                or not all(np.isfinite(v).all() for v in (self.data.qpos, self.data.qvel, self.data.ctrl))):
            raise SimFault("MuJoCo reported divergent state or control")

    def _restore(self, entry):
        mujoco.mj_resetData(self.model, self.data)
        for key, mask in PARTS.items():
            values = np.asarray(entry[key], dtype=np.float64)
            if values.shape != (mujoco.mj_stateSize(self.model, mask),) or not np.isfinite(values).all():
                raise SimFault(f"invalid initial state field: {key}")
            mujoco.mj_setState(self.model, self.data, values, mask)
        mujoco.mj_forward(self.model, self.data)
        if self._objects() != entry["objects"]:
            raise SimFault("initial object poses disagree with the manifest")
        for _ in range(self.scene["settle_steps"]):
            self.step()
        self.data.time = 0.0
        mujoco.mj_forward(self.model, self.data)
        digest = hashlib.sha256(self._state(STATE.mjSTATE_INTEGRATION).astype("<f8").tobytes())
        for pose in self._objects().values():
            digest.update(np.asarray(pose, dtype="<f8").tobytes())
        self.seed, self.streams = entry["seed"], {}
        return digest.hexdigest()

    def reset(self, init_state_id):
        try:
            entry = json.loads(self.manifest_path.read_text(encoding="utf-8"))[init_state_id]
            actual = self._restore(entry)
            expected = self.task.init_states[init_state_id]
            if entry["hash"] != actual or (expected is not None and expected != actual):
                raise SimFault(f"initial state hash mismatch: {init_state_id}", actual)
        except (KeyError, ValueError, TypeError) as exc:
            raise SimFault(f"invalid initial state {init_state_id}: {exc}") from exc
        return actual


def _place_objects(env, rng, state=None):
    m, d = env.model, env.data
    if "layout" in env.scene:
        layout = env.scene["layout"]
        objects, slots = layout.get("objects", []), layout.get("slots", [])
        if len(set(objects)) != len(objects) or len(slots) < len(objects):
            raise ValueError("slot layout needs distinct objects and one slot per object")
        for obj, slot in zip(objects, rng.permutation(len(slots))):
            body = m.body(obj)
            joint = body.jntadr[0]
            if joint < 0 or m.jnt_type[joint] != mujoco.mjtJoint.mjJNT_FREE:
                raise ValueError(f"layout object must have a free joint: {obj}")
            start = m.jnt_qposadr[joint]
            d.qpos[start:start + 3] = slots[slot]
            d.qpos[start + 2] += env.task.half_extents[obj][2]
            angle = np.deg2rad(rng.uniform(-layout["yaw_deg"], layout["yaw_deg"])) / 2
            yaw = np.array([np.cos(angle), 0, 0, np.sin(angle)])
            mujoco.mju_mulQuat(d.qpos[start+3:start+7], yaw, m.qpos0[start+3:start+7])
        # Explicit per-state poses (x y z qw qx qy qz), e.g. which lane is empty in each state.
        for obj, pose in layout.get("states", {}).get(state, {}).items():
            joint = m.body(obj).jntadr[0]
            if joint < 0 or m.jnt_type[joint] != mujoco.mjtJoint.mjJNT_FREE:
                raise ValueError(f"layout object must have a free joint: {obj}")
            start = m.jnt_qposadr[joint]
            d.qpos[start:start + 7] = pose
    else:
        jitter = env.scene["layout_jitter_xy_m"]
        for obj in env.task.half_extents:
            joint = m.body(obj).jntadr[0]
            if joint >= 0 and m.jnt_type[joint] == mujoco.mjtJoint.mjJNT_FREE:
                start = m.jnt_qposadr[joint]
                d.qpos[start:start + 2] += rng.uniform(-jitter, jitter, size=2)


def generate_manifest(task_dir):
    """Write the pre-settle integration states and the verified-start digests."""
    env = Env(task_dir)
    m, d = env.model, env.data
    manifest = {}
    for name in env.task.init_states:
        mujoco.mj_resetData(m, d)
        for arm in env.robot["arms"].values():
            for joint, angle in zip(arm["joints"], arm["ready"], strict=True):
                d.joint(joint).qpos[0] = angle
        for joint, angle in env.scene.get("initial_joints", {}).items():
            d.joint(joint).qpos[0] = angle
        d.ctrl[:] = d.qpos[m.jnt_qposadr[m.actuator_trnid[:, 0]]]
        _place_objects(env, random_stream(name, "layout"), name)
        mujoco.mj_forward(m, d)
        entry = {key: env._state(mask).tolist() for key, mask in PARTS.items()}
        entry.update(seed=name, objects=env._objects())
        entry["hash"] = env._restore(entry)
        manifest[name] = entry
    env.manifest_path.write_text(json.dumps(manifest, allow_nan=False) + "\n", encoding="utf-8")
    return manifest
