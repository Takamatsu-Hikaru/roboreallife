"""Compare each object's compiled contact geometry and inertia with its asset metadata."""

from pathlib import Path

import mujoco
import numpy as np
import yaml

from rrl.sim.scene import Scene


def _bounds(m, g):
    """Tight XYZ extents in the body's frame, including rotated collision shapes."""
    rotation = np.empty(9)
    mujoco.mju_quat2Mat(rotation, m.geom_quat[g])
    axes = rotation.reshape(3, 3)
    # Plain ints: `np.int32 in (mjtGeom..., mjtGeom...)` is False even where `==` is True, so the
    # capsule/cylinder branch was never taken (bolt shanks were reported as unsupported).
    size, pos, kind = m.geom_size[g], m.geom_pos[g], int(m.geom_type[g])
    G = mujoco.mjtGeom
    mesh_, box_, sphere_, ellipsoid_, capsule_, cylinder_ = (int(t) for t in (
        G.mjGEOM_MESH, G.mjGEOM_BOX, G.mjGEOM_SPHERE, G.mjGEOM_ELLIPSOID, G.mjGEOM_CAPSULE, G.mjGEOM_CYLINDER))
    if kind == mesh_:
        mesh = m.mesh(m.geom_dataid[g])
        vertices = m.mesh_vert[mesh.vertadr[0]:mesh.vertadr[0]+mesh.vertnum[0]] @ axes.T + pos
        return vertices.min(axis=0), vertices.max(axis=0)
    if kind == box_:
        half = abs(axes) @ size
    elif kind == sphere_:
        half = size[0]
    elif kind == ellipsoid_:
        half = np.linalg.norm(axes * size, axis=1)
    elif kind in (capsule_, cylinder_):
        radial = 1 if kind == capsule_ else np.linalg.norm(axes[:, :2], axis=1)
        half = size[0] * radial + abs(axes[:, 2]) * size[1]
    else:
        raise ValueError(f"unbounded or unsupported collision geom: {m.geom(g).name}")
    return pos - half, pos + half


def check(ctx):
    model = Scene(ctx.task_dir, task=ctx.task).model
    repo = Path(__file__).resolve().parents[2]
    rows, covered = [], set()
    for path, objects in ctx.config["assets"].items():
        meta = yaml.safe_load((repo / path).read_bytes())
        expected = {k: meta[k] for k in ("mass_kg", "dimensions_m", "friction")}
        for name in objects:
            body = model.body(name).id
            physical = np.flatnonzero((model.geom_bodyid == body) & ((model.geom_contype | model.geom_conaffinity) != 0))
            if not len(physical):
                raise ValueError(f"{name}: missing collision geometry")
            low, high = zip(*(_bounds(model, g) for g in physical))
            dimensions = np.max(high, axis=0) - np.min(low, axis=0)
            friction = np.unique(model.geom_friction[physical], axis=0)
            actual = dict(mass_kg=float(model.body_mass[body]), dimensions_m=dimensions.tolist(), friction=friction.tolist())
            basis = {k: meta.get(k) for k in ("measurement_basis", "friction_basis")}
            checks = {k: np.shape(expected[k]) == (() if k == "mass_kg" else (3,))
                      and bool(np.allclose(actual[k], expected[k], atol=1e-8, rtol=1e-6)) for k in actual}
            checks.update(basis=all(isinstance(v, str) and v.strip() for v in basis.values()), unique=name not in covered)
            rows.append(dict(object=name, metadata=path, basis=basis, expected=expected, actual=actual,
                             failed=[k for k, ok in checks.items() if not ok], ok=all(checks.values())))
            covered.add(name)
    if covered != ctx.task.half_extents.keys():
        rows.append(dict(ok=False, inventory_difference=sorted(covered ^ ctx.task.half_extents.keys())))
    return rows
