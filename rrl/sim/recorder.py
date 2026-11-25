"""Sample physical evidence and preserve the exact visual input to each decision."""

from copy import deepcopy
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image


class Recorder:
    """Call sample after every physics step, including the initial settled state."""

    def __init__(self, env, frequency=50):
        self.env = env
        m = env.model
        self.dt = m.opt.timestep
        self.period = round(1 / (self.dt * frequency))
        if not np.isclose(self.period * self.dt * frequency, 1, rtol=0, atol=1e-10):
            raise ValueError("sampling period must be a multiple of the physics timestep")
        self.objects = {m.body(name).id: name for name in env.task.half_extents}
        # One geom can carry several support regions (e.g. seven lanes on one shelf plate), and one
        # region can span several geoms (e.g. the rollers of a conveyor).
        self.surfaces = {}
        for region, geoms in env.scene["surfaces"].items():
            for g in geoms if isinstance(geoms, list) else [geoms]:
                self.surfaces.setdefault(m.geom(g).id, []).append(region)
        # Per arm, the two jaws as sets of bodies. An object is held when it touches both jaws.
        # Robots without "jaws" fall back to one body per jaw (the listed fingers).
        self.jaws = [[{m.body(n).id for n in jaw} for jaw in arm["jaws"]] if "jaws" in arm
                     else [{m.body(n).id} for n in arm["fingers"]] for arm in env.robot["arms"].values()]
        self.arm_names = list(env.robot["arms"])
        # Every body of the robot's kinematic tree: contact with any of them counts as "touched by the
        # robot" (judge 2.6.0 never_touched).
        root = m.body_rootid[m.body(env.robot["base_body"]).id]
        self.robot_bodies = {b for b in range(m.nbody) if m.body_rootid[b] == root}
        self.last_step = -1
        self.last_contacts = None
        self.index = 0

    def _contacts(self):
        m, d = self.env.model, self.env.data
        touches = {name: set() for name in self.objects.values()}
        pairs = set()
        for contact in d.contact:
            if contact.dist > 0 or contact.efc_address < 0:
                continue
            a, b = contact.geom
            for own, other in ((a, b), (b, a)):
                obj = self.objects.get(m.geom_bodyid[own])
                if obj is None:
                    continue
                body = m.geom_bodyid[other]
                touches[obj].add(body)
                for name in (self.objects.get(body), *self.surfaces.get(other, ())):
                    if name and name != obj:
                        pairs.add(tuple(sorted((obj, name))))
        holding_by = {obj: [arm for arm, jaws in zip(self.arm_names, self.jaws) if all(jaw & bodies for jaw in jaws)]
                      for obj, bodies in touches.items()}
        holding_by = {obj: arms for obj, arms in sorted(holding_by.items()) if arms}
        touched = sorted(obj for obj, bodies in touches.items() if bodies & self.robot_bodies)
        return sorted(pairs), sorted(holding_by), holding_by, touched

    def sample(self, wall_time, force=False):
        m, d = self.env.model, self.env.data
        step = round(d.time / self.dt)
        if step == self.last_step:
            return None
        contacts, holding, holding_by, touched = self._contacts()
        if not force and step % self.period and (contacts, holding_by, touched) == self.last_contacts:
            return None
        self.last_contacts = contacts, holding_by, touched
        self.last_step = step
        objects = {}
        velocity = np.empty(6)
        for body, name in self.objects.items():
            mujoco.mj_objectVelocity(m, d, mujoco.mjtObj.mjOBJ_XBODY, body, velocity, 0)
            objects[name] = dict(pos=d.xpos[body].tolist(), quat=d.xquat[body].tolist(),
                                 lin_vel=velocity[3:].tolist())
        frame = dict(type="frame", index=self.index, sim_time=round(step * self.dt, 12),
                     wall_time=wall_time, objects=objects, holding=holding, holding_by=holding_by,
                     touched_by_robot=touched, contacts=[list(pair) for pair in contacts])
        self.index += 1
        return frame


def save_observation(observation, trace_dir, image_dir, index):
    """Store lossless pixels before act() can mutate its input. Paths are trace-relative."""
    root = Path(trace_dir)
    directory = root / image_dir
    directory.mkdir(parents=True, exist_ok=True)
    snapshot = deepcopy({k: v for k, v in observation.items() if k != "images"})
    snapshot["image_cameras"] = list(observation["images"])
    snapshot["images"] = []
    for i, pixels in enumerate(observation["images"].values()):
        path = directory / f"{index:05d}-{i}.png"
        Image.fromarray(pixels).save(path)
        snapshot["images"].append(path.relative_to(root).as_posix())
    return snapshot
