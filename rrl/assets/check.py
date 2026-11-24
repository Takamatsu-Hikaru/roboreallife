"""Compile and drop a single asset. Measure both its contact envelope and its rendered mesh."""

from itertools import product
from xml.etree import ElementTree as ET
import hashlib
import json
from types import SimpleNamespace

import mujoco
import numpy as np
from PIL import Image

from .library import AssetLibrary
from rrl.sim.render import Renderer


def _bounds(model, data, body_id):
    corners = np.array(list(product((-1, 1), repeat=3)))
    points = {"visual": [], "collision": []}
    for g in np.flatnonzero(model.geom_bodyid == body_id):
        if model.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
            mesh = model.geom_dataid[g]
            start = model.mesh_vertadr[mesh]
            local = model.mesh_vert[start:start + model.mesh_vertnum[mesh]]
            kind = "visual"
        else:
            size = model.geom_size[g]
            if model.geom_type[g] == mujoco.mjtGeom.mjGEOM_CYLINDER:
                size = np.array([size[0], size[0], size[1]])  # radius, half-height
            local = corners * size
            kind = "collision"
        points[kind].extend(local @ data.geom_xmat[g].reshape(3, 3).T + data.geom_xpos[g])
    return {k: (np.min(v, axis=0), np.max(v, axis=0)) for k, v in points.items()}


def _stage(library, key):
    root = ET.Element("mujoco")
    ET.SubElement(root, "option", timestep=".002", integrator="implicitfast")
    ET.SubElement(root, "statistic", extent=str(max(library.meta(key)["dimensions_m"])))
    world = ET.SubElement(root, "worldbody")
    ET.SubElement(world, "geom", type="plane", name="stage", size="0 0 .01", rgba=".76 .78 .76 1")
    ET.SubElement(world, "light", pos="-3 -1 2", dir="1 .3 -.55", directional="true", diffuse=".96 .96 .96")
    ET.SubElement(world, "light", pos="1 2 3", dir="-.3 -.6 -1", directional="true", diffuse=".58 .58 .58", castshadow="false")
    ET.SubElement(world, "camera", name="product", fovy="32")
    library.place(root, key, "item", dynamic=True)
    model = mujoco.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    return model, data


def inspect(key, library=None, thumbnail=None):
    library = library or AssetLibrary()
    meta = library.meta(key)
    for path, expected in meta["sha256"].items():
        if hashlib.sha256((library.root / key / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"{key}/{path}: SHA-256 differs from the asset manifest")
    model, data = _stage(library, key)
    item = model.body("item").id
    bounds = _bounds(model, data, item)
    low, high = bounds["collision"]
    data.qpos[2] += .10 - low[2]
    mujoco.mj_forward(model, data)
    mujoco.mj_step(model, data, nstep=750)
    speeds, heights, gaps = [], [], []
    for _ in range(125):  # Last 0.25 s of a 1.75 s trial, at 500 Hz.
        mujoco.mj_step(model, data)
        speeds.append([np.linalg.norm(data.qvel[:3]), np.linalg.norm(data.qvel[3:6])])
        heights.append(data.xpos[item, 2])
        floor_gaps = [c.dist for c in data.contact if model.geom("stage").id in c.geom]
        gaps.append(min(floor_gaps, default=np.inf))
    vmax, wmax = np.max(speeds, axis=0)
    penetration = max(0., -min(gaps))
    dimensions = {name: (b-a).tolist() for name, (a,b) in bounds.items()}
    physical = np.flatnonzero((model.geom_bodyid == item) & (model.geom_contype != 0))
    # Geoms with contact priority carry their own declared surface friction (e.g. low-friction
    # lane rails, meta "lane_friction"); every other geom must use the asset's friction.
    own = physical[model.geom_priority[physical] > 0]
    plain = physical[model.geom_priority[physical] == 0]
    friction_ok = np.allclose(model.geom_friction[plain], meta["friction"]) and (
        not len(own) or ("lane_friction" in meta and np.allclose(model.geom_friction[own], meta["lane_friction"])))
    criteria = dict(dimensions=all(np.allclose(v, meta["dimensions_m"], atol=.0003) for v in dimensions.values()),
                    mass=np.isclose(model.body_mass[item], meta["mass_kg"], rtol=1e-5),
                    friction=bool(friction_ok),
                    supported=np.isfinite(gaps).all(), penetration=penetration < .0005,
                    linear_speed=vmax < .001, angular_speed=wmax < .01, jitter=np.ptp(heights) < .0001)
    if thumbnail:
        centre = (low+high)/2 + data.xpos[item]
        span = max(high-low)
        model.cam_pos[0] = centre + np.array([-1.69,-.71,.75])*span
        z = model.cam_pos[0] - centre
        z /= np.linalg.norm(z)
        x = np.cross([0,0,1], z)
        x /= np.linalg.norm(x)
        mujoco.mju_mat2Quat(model.cam_quat[0], np.stack((x, np.cross(z,x), z), axis=1).ravel())
        mujoco.mj_forward(model, data)
        env = SimpleNamespace(model=model, data=data, scene=dict(render_mode="fast", cameras={"product":dict(width=768,height=544)}))
        renderer = Renderer(env, backend="filament")
        try:
            Image.fromarray(renderer.render("product")).resize((384,272), Image.Resampling.LANCZOS).save(thumbnail)
        finally:
            renderer.close()
    return dict(asset=key, version=meta["version"], metadata_sha256=hashlib.sha256((library.root/key/"meta.yaml").read_bytes()).hexdigest(),
                mujoco=mujoco.__version__, passed=bool(all(criteria.values())),
                checks={k:bool(v) for k,v in criteria.items()}, dimensions_m=dimensions, mass_kg=float(model.body_mass[item]),
                drop_height_m=.1, settled_window_s=.25, max_linear_m_s=float(vmax), max_angular_rad_s=float(wmax),
                max_penetration_m=float(penetration), vertical_jitter_m=float(np.ptp(heights)))


if __name__ == "__main__":
    import sys
    # Optional library directory, e.g. assets/store; the pharmacy library is the default.
    library = AssetLibrary(sys.argv[1] if len(sys.argv) > 1 else None)
    success = True
    for path in sorted(library.root.glob("*/meta.yaml")):
        folder = path.parent
        result = inspect(folder.name, library, folder / "thumbnail.png")
        (folder / "check.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
        print(folder.name, result["passed"], result["checks"], flush=True)
        success &= result["passed"]
    raise SystemExit(0 if success else 1)
