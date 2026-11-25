"""Check parcel fixture geometry, frozen physics and clearance on recorded reference runs."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
from itertools import product
import json
from multiprocessing import get_context
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
import numpy as np
import yaml

from rrl.sim.control import Controller
from rrl.sim.env import Env
from rrl.sim.scene import Scene
from rrl.trace import read_trace


TASKS = ("parcel_induct_v0", "parcel_lookalike_v0", "parcel_faceup_v0", "parcel_jam_v0")
MODEL_FIELDS = (
    "qpos0", "qpos_spring", "body_parentid", "body_pos", "body_quat", "body_ipos", "body_iquat",
    "body_mass", "body_inertia", "jnt_type", "jnt_bodyid", "jnt_qposadr", "jnt_dofadr",
    "jnt_pos", "jnt_axis", "jnt_limited", "jnt_range", "jnt_stiffness", "dof_parentid",
    "dof_bodyid", "dof_jntid", "dof_damping", "dof_armature", "dof_frictionloss",
    "actuator_trntype", "actuator_trnid", "actuator_gear", "actuator_gainprm", "actuator_biasprm",
    "actuator_dynprm", "actuator_ctrlrange", "actuator_forcerange",
)
GEOM_FIELDS = (
    "bodyid", "type", "contype", "conaffinity", "condim", "priority", "pos", "quat", "size",
    "friction", "solmix", "solref", "solimp", "margin", "gap", "rbound", "aabb",
)
ASSET_PHYSICS = (
    "dimensions_m", "mass_kg", "friction", "origin", "top_height_m", "belt_top_m", "belt_width_m",
    "belt_length_m", "inner_m", "floor_top_m", "label_face",
)
SURFACE_PRINT = ("zone_", "hall_floor_line_")
TOLERANCE = .001
SIGNS = np.array(list(product((-1, 1), repeat=3)))
BOX = mujoco.mjtGeom.mjGEOM_BOX
MESH = mujoco.mjtGeom.mjGEOM_MESH
SPHERE = mujoco.mjtGeom.mjGEOM_SPHERE


def digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def collider_ids(model):
    return np.flatnonzero(model.geom_contype | model.geom_conaffinity)


def fixture_world(scene):
    return ET.parse(scene.task.scene_ref).getroot().find("worldbody")


def geom_signature(model, geom, fields):
    row = {key: getattr(model, f"geom_{key}")[geom].tolist() for key in fields}
    if model.geom_type[geom] == MESH:
        mesh = model.geom_dataid[geom]
        verts = model.mesh_vertadr[mesh]
        faces = model.mesh_faceadr[mesh]
        row["vertices"] = digest(model.mesh_vert[verts:verts + model.mesh_vertnum[mesh]].tolist())
        row["faces"] = digest(model.mesh_face[faces:faces + model.mesh_facenum[mesh]].tolist())
    return digest(row)


def snapshot():
    result = {}
    for name in TASKS:
        directory = Path("tasks") / name
        task = yaml.safe_load((directory / "task.yaml").read_bytes())
        manifest = json.loads((directory / task["scene"]["manifest"]).read_bytes())
        scene = Scene(directory)
        model = scene.model
        fields = {key: digest(getattr(model, key).tolist()) for key in MODEL_FIELDS}
        fields["bodies"] = digest([model.body(i).name for i in range(model.nbody)])
        physical_xml = {}
        for node in fixture_world(scene).iter("geom"):
            if node.get("contype") == node.get("conaffinity") == "0":
                continue
            physical_xml[node.get("name")] = {
                key: value for key, value in node.attrib.items() if key not in {"material", "rgba"}
            }
        colliders = {}
        per_body = defaultdict(int)
        for geom in collider_ids(model):
            geom = int(geom)
            body = int(model.geom_bodyid[geom])
            per_body[body] += 1
            fallback = f"{model.body(body).name}/collider-{per_body[body]}"
            colliders[model.geom(geom).name or fallback] = geom_signature(model, geom, GEOM_FIELDS)
        robot = model.body_rootid[model.body(scene.robot["base_body"]).id]
        robot_geoms = {}
        per_body.clear()
        for geom in np.flatnonzero(model.body_rootid[model.geom_bodyid] == robot):
            geom = int(geom)
            body = int(model.geom_bodyid[geom])
            per_body[body] += 1
            fallback = f"{model.body(body).name}/geom-{per_body[body]}"
            robot_geoms[model.geom(geom).name or fallback] = geom_signature(
                model, geom, ("bodyid", "type", "pos", "quat", "size", "group", "rgba")
            )
        result[name] = {
            "task": digest(task),
            "layout": digest(yaml.safe_load(Path(task["scene"]["config"]).read_bytes())),
            "manifest": digest(manifest),
            "pinned hashes": dict(scene.task.init_states),
            "manifest hashes": {state: row["hash"] for state, row in manifest.items()},
            "fixture options": ET.parse(scene.task.scene_ref).getroot().find("option").attrib,
            "fixture colliders": physical_xml,
            "compiled model": fields,
            "compiled colliders": colliders,
            "collision order": list(colliders),
            "inherited robot geometry": robot_geoms,
        }
    result["asset metadata"] = {}
    for path in sorted(Path("assets/parcel").glob("*/meta.yaml")):
        metadata = yaml.safe_load(path.read_bytes())
        model_xml = ET.parse(path.with_name("model.xml")).getroot()
        colliders = [
            {key: value for key, value in geo.attrib.items() if key not in {"material", "rgba"}}
            for geo in model_xml.findall("worldbody/body/geom")
            if geo.get("contype") != "0" or geo.get("conaffinity") != "0"
        ]
        result["asset metadata"][path.parent.name] = {
            "properties": {key: metadata[key] for key in ASSET_PHYSICS if key in metadata},
            "colliders": colliders,
        }
    return result


def vertices(model, data, geom):
    kind = model.geom_type[geom]
    if kind == MESH:
        mesh = model.geom_dataid[geom]
        start = model.mesh_vertadr[mesh]
        points = model.mesh_vert[start:start + model.mesh_vertnum[mesh]]
    elif kind == BOX:
        points = SIGNS * model.geom_size[geom]
    elif kind == SPHERE:
        return data.geom_xpos[geom] + SIGNS * model.geom_size[geom, 0]
    else:
        raise ValueError(f"Unsupported fixture geometry: {model.geom(geom).name} (type {kind})")
    return points @ data.geom_xmat[geom].reshape(3, 3).T + data.geom_xpos[geom]


def bounds(points):
    return np.array([points.min(axis=0), points.max(axis=0)])


def bounds_mm(box):
    return np.round(box * 1000, 3).tolist()


def report_inherited_robot_bounds():
    """Measure the original Galbot's declared render and contact groups at the L1 reset."""
    env = Env(Path("tasks") / TASKS[0])
    state = next(iter(env.task.init_states))
    env.reset(state)
    model, data = env.model, env.data
    root = model.body_rootid[model.body(env.robot["base_body"]).id]
    physical = set(collider_ids(model))
    visual_parts, contact_parts, single_sided = [], [], []
    rows = []
    for body in np.flatnonzero(model.body_rootid == root):
        name = model.body(int(body)).name
        ids = np.flatnonzero(model.geom_bodyid == body)
        visual = [vertices(model, data, geom) for geom in ids if model.geom_group[geom] == 2]
        contact = [vertices(model, data, geom) for geom in ids if geom in physical]
        visual_parts.extend(visual)
        contact_parts.extend(contact)
        if visual and contact:
            rendered = bounds(np.concatenate(visual))
            collision = bounds(np.concatenate(contact))
            rows.append((np.abs(rendered - collision).max(), name, rendered, collision))
        elif visual or contact:
            single_sided.append(name)
    rendered = bounds(np.concatenate(visual_parts))
    collision = bounds(np.concatenate(contact_parts))
    whole_delta = np.abs(rendered - collision).max() * 1000
    print(f"Inherited Galbot {TASKS[0]}/{state}: visual AABB (mm) {bounds_mm(rendered)}, "
          f"collision AABB (mm) {bounds_mm(collision)}, aggregate max bound delta {whole_delta:.3f} mm")
    passing = sum(delta <= TOLERANCE for delta, *_ in rows)
    print(f"Inherited Galbot: {passing}/{len(rows)} links with both groups within 1 mm; "
          f"{len(single_sided)} links with only one group: {', '.join(single_sided)}")
    for delta, name, rendered, collision in sorted(rows, key=lambda row: row[1]):
        print(f"Inherited Galbot/{name}: visual AABB (mm) {bounds_mm(rendered)}, "
              f"collision AABB (mm) {bounds_mm(collision)}, max bound delta {delta * 1000:.3f} mm")


def audit_bounds(name):
    scene = Scene(Path("tasks") / name)
    model = scene.model
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    world = fixture_world(scene)
    fixture_ids = {model.geom(node.get("name")).id for node in world.iter("geom")}
    colliders = sorted(fixture_ids & set(collider_ids(model)))
    contact_bodies = sorted({model.geom_bodyid[geom] for geom in colliders})
    errors = []
    for body in contact_bodies:
        contacts = [geom for geom in colliders if model.geom_bodyid[geom] == body]
        # Worldbody fixtures use the rendered primitive itself as the collider.
        groups = [[geom] for geom in contacts] if body == 0 else [contacts]
        for group in groups:
            label = model.geom(group[0]).name if body == 0 else model.body(int(body)).name
            if body == 0:
                visible = group
            else:
                visible = [
                    geom for geom in sorted(fixture_ids) if model.geom_bodyid[geom] == body
                    and model.geom_rgba[geom, 3] > 0
                ]
            visual = np.concatenate([vertices(model, data, geom) for geom in visible])
            contact = [vertices(model, data, geom) for geom in group]
            visual_box = bounds(visual)
            contact_box = bounds(np.concatenate(contact))
            bound_delta = np.abs(visual_box - contact_box).max()
            corner_deltas = {}
            outside = []
            for geom, box in zip(group, contact):
                # Check constituent contact boxes as well as overall bounds. A missing/short
                # rail or wall can hide inside the unchanged whole-object AABB.
                distances = np.linalg.norm(box[:, None, :] - visual[None, :, :], axis=2)
                corner_deltas[model.geom(geom).name] = distances.min(axis=1).max()
                local = (visual - data.geom_xpos[geom]) @ data.geom_xmat[geom].reshape(3, 3)
                outside.append(np.linalg.norm(np.maximum(np.abs(local) - model.geom_size[geom], 0), axis=1))
            outside_delta = np.array(outside).min(axis=0).max()
            corner_delta = max(corner_deltas.values())
            print(f"{name}/{label}: visual AABB (mm) {bounds_mm(visual_box)}, "
                  f"collision AABB (mm) {bounds_mm(contact_box)}, max bound delta {bound_delta * 1000:.3f} mm, "
                  f"max contact corner delta {corner_delta * 1000:.3f} mm, "
                  f"max visual vertex outside collision {outside_delta * 1000:.3f} mm")
            if max(bound_delta, corner_delta, outside_delta) > TOLERANCE + 1e-8:
                failed = ", ".join(f"{part}={delta * 1000:.3f} mm" for part, delta in corner_deltas.items()
                                   if delta > TOLERANCE)
                errors.append(f"{name}/{label}: visual geometry exceeds 1 mm tolerance {failed}")

    for geom in sorted(fixture_ids):
        geom_name = model.geom(geom).name
        if not geom_name.startswith(SURFACE_PRINT):
            continue
        surface = model.geom("conveyor_belt" if geom_name.startswith("zone_") else "hall_floor").id
        offset = bounds(vertices(model, data, geom))[1, 2] - bounds(vertices(model, data, surface))[1, 2]
        print(f"{name}/{geom_name}: printed top above contact surface {offset * 1000:.3f} mm")
        if abs(offset) > TOLERANCE + 1e-8:
            errors.append(f"{name}/{geom_name}: print offset exceeds 1 mm")
    return errors


def compare(expected_path):
    before = json.loads(expected_path.read_text(encoding="utf-8"))
    after = snapshot()
    errors = []
    for scope in sorted(before.keys() | after.keys()):
        expected, actual = before.get(scope, {}), after.get(scope, {})
        for field in sorted(expected.keys() | actual.keys()):
            old, new = expected.get(field), actual.get(field)
            if old != new:
                changed = []
                if isinstance(old, dict) and isinstance(new, dict):
                    changed = sorted(key for key in old.keys() | new.keys() if old.get(key) != new.get(key))
                errors.append(f"{scope}: {field}" + (f" ({', '.join(changed)})" if changed else ""))
        if expected == actual:
            print(f"{scope}: physics and frozen state baseline match")
    for name in TASKS:
        errors.extend(audit_bounds(name))
    report_inherited_robot_bounds()
    if errors:
        raise SystemExit("C2 AUDIT FAILED\n" + "\n".join(errors))
    print("C2 PHYSICS AND PARCEL FIXTURE BOUNDS AUDIT PASS")


class Clearance:
    def __init__(self, env):
        model = env.model
        world = fixture_world(env)
        physical = set(collider_ids(model))
        fixtures = [model.geom(node.get("name")).id for node in world.iter("geom")]
        fixture_bodies = {model.geom_bodyid[g] for g in fixtures if g in physical}
        decoration_ids = np.array([
            g for g in fixtures if g not in physical and not model.geom(g).name.startswith(SURFACE_PRINT)
            and (model.geom_bodyid[g] == 0 or model.geom_bodyid[g] not in fixture_bodies
                 or model.geom(g).name.startswith("decor_"))
        ], dtype=int)
        shoulders = {model.jnt_bodyid[model.joint(arm["joints"][0]).id]
                     for arm in env.robot["arms"].values()}
        # MuJoCo lists each parent before its children. Follow both articulated branches so
        # the gripper knuckles, wrist cameras and any other descendants are covered by name.
        arm_bodies = set(shoulders)
        for body, parent in enumerate(model.body_parentid):
            if parent in arm_bodies:
                arm_bodies.add(body)
        self.arms = np.flatnonzero(np.isin(model.geom_bodyid, list(arm_bodies)))
        if not len(decoration_ids) or not len(self.arms):
            raise ValueError("Could not find decorations or arm geometry")
        self.env = env
        self.count = 0
        self.minimum = (float("inf"), "", "", 0.)
        self.decor_names = [model.geom(int(geom)).name for geom in decoration_ids]
        self.decor_bounds = self.world_bounds(decoration_ids)

    def world_bounds(self, ids):
        data = self.env.data
        rotation = data.geom_xmat[ids].reshape(-1, 3, 3)
        centre, half = np.moveaxis(self.env.model.geom_aabb[ids].reshape(-1, 2, 3), 1, 0)
        world_centre = data.geom_xpos[ids] + (rotation @ centre[..., None])[..., 0]
        world_half = (np.abs(rotation) @ half[..., None])[..., 0]
        return world_centre - world_half, world_centre + world_half

    def sample(self):
        model = self.env.model
        lo, hi = self.world_bounds(self.arms)
        decor_lo, decor_hi = self.decor_bounds
        # The AABB enclosing both arms gives a lower distance bound for every link. Static
        # decorations beyond the best distance so far cannot change the minimum.
        broad_gap = np.maximum(np.maximum(decor_lo - hi.max(axis=0), lo.min(axis=0) - decor_hi), 0)
        shortlist = np.flatnonzero(np.einsum("ij,ij->i", broad_gap, broad_gap) <= self.minimum[0] ** 2)
        self.count += 1
        if not len(shortlist):
            return
        separation = np.maximum(decor_lo[shortlist][None, :, :] - hi[:, None, :],
                                lo[:, None, :] - decor_hi[shortlist][None, :, :])
        np.maximum(separation, 0, out=separation)
        distances_squared = np.einsum("ijk,ijk->ij", separation, separation)
        pair = np.unravel_index(distances_squared.argmin(), distances_squared.shape)
        value = float(np.sqrt(distances_squared[pair]))
        if value < self.minimum[0]:
            arm = int(self.arms[pair[0]])
            self.minimum = (value, model.body(int(model.geom_bodyid[arm])).name, self.decor_names[shortlist[pair[1]]],
                            float(self.env.data.time))


def replay(env, trace, clearance):
    """Reapply recorded actions through the real controller and check replay on every decision."""
    dt = env.model.opt.timestep
    control = Controller(env, trace.header["control_mode"])
    frames = {round(row["sim_time"] / dt): row for row in trace.frames}
    last_tick = max(frames)

    def current_tick():
        return round(env.data.time / dt)

    def check_frame(at):
        if current_tick() != at:
            raise ValueError(f"Expected trace physics tick {at}, replay is at {current_tick()}")
        for name, state in frames[at]["objects"].items():
            if not (np.allclose(env.data.body(name).xpos, state["pos"], rtol=0, atol=1e-10)
                    and np.allclose(env.data.body(name).xquat, state["quat"], rtol=0, atol=1e-10)):
                raise ValueError(f"{name} pose changed at trace physics tick {at}")

    clearance.sample()
    for index, decision in enumerate(trace.decisions):
        at = round(decision["sim_time"] / dt)
        goal = round(trace.decisions[index + 1]["sim_time"] / dt) if index + 1 < len(trace.decisions) else last_tick
        check_frame(at)
        recorded = decision["input"]["proprioception"]
        for group, positions in control.proprioception().items():
            if positions.keys() != recorded[group].keys() or any(
                abs(position - recorded[group][joint]) > 1e-10 for joint, position in positions.items()
            ):
                raise ValueError(f"Robot {group} changed at trace decision {index}")
        if at == goal and "feedback" not in decision:
            continue
        if decision["action"] == {"done": True}:
            while current_tick() < goal:
                env.step()
                clearance.sample()
        else:
            def after_step():
                clearance.sample()
                return current_tick() >= goal

            feedback = control.execute(decision["action"], after_step)
            if feedback != decision.get("feedback"):
                raise ValueError(f"Controller feedback changed at decision {index}")
    check_frame(last_tick)


def audit_task_paths(name, tag, runs):
    errors = []
    env = Env(Path("tasks") / name)
    directory = runs / f"{name}_{tag}_reference" / "traces"
    seen = set()
    nearest = (float("inf"), "", "", "", 0.)
    samples = 0
    for path in sorted(directory.glob("*/trace.jsonl")):
        trace = read_trace(path)
        state = trace.header["init_state"]
        if state in seen:
            raise ValueError(f"Duplicate reference trace for {name}/{state}")
        seen.add(state)
        if trace.end["reason"] != "success":
            raise ValueError(f"Reference did not succeed for {name}/{state}")
        if trace.header["versions"]["assets"] != env.asset_version:
            raise ValueError(f"Scene changed since recording {name}/{state}")
        if env.reset(state) != trace.header["init_state_hash"]:
            raise ValueError(f"Frozen state changed since recording {name}/{state}")
        clearance = Clearance(env)
        replay(env, trace, clearance)
        samples += clearance.count
        distance, arm, deco, time = clearance.minimum
        if distance < nearest[0]:
            nearest = (distance, state, arm, deco, time)
        if distance <= 0:
            errors.append(f"{name}/{state}: {arm} AABB overlaps {deco} at {time:.3f} s")
    if seen != env.task.init_states.keys():
        raise ValueError(f"Incomplete reference traces for {name}: {sorted(seen)}")
    distance, state, arm, deco, time = nearest
    summary = (f"{name}: {len(seen)} reference paths, {samples} samples, {len(clearance.arms)} arm geoms, "
               f"{len(clearance.decor_names)} decoration bounds, minimum AABB separation {distance * 1000:.2f} mm "
               f"({state}, {arm}, {deco}, {time:.3f} s)")
    return summary, errors


def audit_paths(tag, runs):
    errors = []
    with ProcessPoolExecutor(len(TASKS), mp_context=get_context("spawn")) as pool:
        futures = {name: pool.submit(audit_task_paths, name, tag, runs) for name in TASKS}
        for name, future in futures.items():
            try:
                summary, task_errors = future.result()
            except Exception as exc:
                errors.append(f"{name}: {type(exc).__name__}: {exc}")
            else:
                print(summary, flush=True)
                errors.extend(task_errors)
    if errors:
        raise SystemExit("C2 DECORATION AUDIT FAILED\n" + "\n".join(errors))
    print("C2 DECORATION AUDIT PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for mode in ("snapshot", "compare"):
        commands.add_parser(mode).add_argument("baseline", type=Path)
    paths = commands.add_parser("paths")
    paths.add_argument("tag")
    paths.add_argument("--runs", type=Path, default=Path("/data/rrl/roboreallife/runs"))
    args = parser.parse_args()
    if args.command == "snapshot":
        args.baseline.parent.mkdir(parents=True, exist_ok=True)
        args.baseline.write_text(json.dumps(snapshot(), indent=2) + "\n", encoding="utf-8")
        print(f"Captured physics and frozen states for {len(TASKS)} parcel tasks in {args.baseline}")
    elif args.command == "compare":
        compare(args.baseline)
    else:
        audit_paths(args.tag, args.runs)


if __name__ == "__main__":
    main()
