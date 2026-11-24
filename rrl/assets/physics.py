"""Physical-plausibility probes for one asset, each compared with a closed-form expectation.

tilt   A plate under the object tilts slowly. Rigid-body statics says the object tips first if
       atan(d / h) < atan(mu), else it slides first at atan(mu); d is the horizontal distance from
       the centre of mass to the downhill support edge, h the height of the centre of mass.
push   A frictionless paddle pushes the object sideways at height z above the support. The object
       tips about its far edge if z > d_far / mu, otherwise it slides along without tipping.
drop   Released upright from 0.30 m: report rebound, settle time and whether it stays upright.
rest   Left on a flat plate for 3 s: report drift and rotation.

The object's own friction governs every pair here: MuJoCo combines a contact pair by taking the
larger friction of the two geoms, so the plate and paddle carry almost none. Solver options can be
copied from a scene file so the probe uses the same contact model as that scene.

    python -m rrl.assets.physics assets/store [--scene scenes/store_restock_v0/scene.xml] [--only drink_01]
"""

import argparse
import json
from math import atan, degrees
from pathlib import Path
from xml.etree import ElementTree as ET

import mujoco
import numpy as np

from .check import _bounds
from .library import AssetLibrary

TILT_RATE_DEG_S = 2.0
EVENT_SLIDE_M = .005
EVENT_TIP_DEG = 4.0
ANGLE_TOLERANCE_DEG = 2.0


def _stage(library, key, option=None, paddle_z=None):
    root = ET.Element("mujoco")
    opt = ET.SubElement(root, "option", timestep=".002", integrator="implicitfast")
    for name, value in (option or {}).items():
        opt.set(name, value)
    world = ET.SubElement(root, "worldbody")
    plate = ET.SubElement(world, "body", name="plate", mocap="true")
    ET.SubElement(plate, "geom", name="plate", type="box", size=".5 .5 .01", pos="0 0 -.01",
                  friction="1e-4 1e-6 1e-7", priority="0")
    if paddle_z is not None:
        paddle = ET.SubElement(world, "body", name="paddle", mocap="true", pos=f"-.5 0 {paddle_z}")
        # Higher priority: this geom's (near-zero) friction is used for its contacts.
        ET.SubElement(paddle, "geom", name="paddle", type="box", size=".004 .2 .004",
                      friction="1e-4 1e-6 1e-7", priority="2")
    library.place(root, key, "item", dynamic=True)
    model = mujoco.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    item = model.body("item").id
    low, _ = _bounds(model, data, item)["collision"]
    data.qpos[2] -= low[2] - 1e-4  # rest the lowest collision point on the plate
    mujoco.mj_forward(model, data)
    return model, data, item


def _object_mu(model, item):
    physical = np.flatnonzero((model.geom_bodyid == item) & (model.geom_contype != 0))
    return float(model.geom_friction[physical, 0].max())


def _support_geometry(model, data, item):
    """Centre-of-mass height and horizontal distances to the -x and +x support edges."""
    low, high = _bounds(model, data, item)["collision"]
    com = data.xipos[item]
    return com[2] - low[2], com[0] - low[0], high[0] - com[0], high[2] - low[2]


def _settle(model, data, seconds=.5):
    mujoco.mj_step(model, data, nstep=int(seconds / model.opt.timestep))


def tilt(library, key, option=None):
    """Tilt about the y axis so that the downhill direction is -x."""
    model, data, item = _stage(library, key, option)
    _settle(model, data)
    h, d_down, _, _ = _support_geometry(model, data, item)
    mu = _object_mu(model, item)
    tip_deg, slide_deg = degrees(atan(d_down / h)), degrees(atan(mu))
    expected = "tip" if tip_deg < slide_deg else "slide"
    # Watch the point of the body that sits on the plate under its origin, not the origin itself: an
    # origin high above the base (a bag with handles: 0.17 m) moves sideways by h*sin(lean) as soon as
    # the object starts to tip, and read as a slide before the lean reached EVENT_TIP_DEG / 2.
    low, _ = _bounds(model, data, item)["collision"]
    rot0 = data.xmat[item].reshape(3, 3).copy()
    foot_local = rot0.T @ (np.array([*data.xpos[item][:2], low[2]]) - data.xpos[item])
    def foot():
        return data.xpos[item] + data.xmat[item].reshape(3, 3) @ foot_local
    start = foot()
    dt, angle, event = model.opt.timestep, 0., None
    while angle < 75 and event is None:
        angle += TILT_RATE_DEG_S * dt
        half = np.radians(angle) / 2
        # A positive rotation about +y lowers the +x edge, so rotate by -angle to lower the -x edge.
        data.mocap_quat[0] = [np.cos(half), 0, -np.sin(half), 0]
        mujoco.mj_step(model, data)
        plate_rot = data.xmat[model.body("plate").id].reshape(3, 3)
        # The plate turns about the world origin, so the object's position in the plate frame stays
        # equal to its starting position unless it actually moves on the plate.
        rel = plate_rot.T @ foot() - start
        obj_up = data.xmat[item].reshape(3, 3)[:, 2]
        lean = degrees(np.arccos(np.clip(obj_up @ plate_rot[:, 2], -1, 1)))
        if lean > EVENT_TIP_DEG:
            event = "tip"
        elif abs(rel[0]) > EVENT_SLIDE_M and lean < EVENT_TIP_DEG / 2:
            event = "slide"
    target = tip_deg if expected == "tip" else slide_deg
    passed = event == expected and abs(angle - target) <= ANGLE_TOLERANCE_DEG
    return dict(expected_event=expected, expected_deg=round(target, 2), event=event, at_deg=round(angle, 2),
                tip_deg_theory=round(tip_deg, 2), slide_deg_theory=round(slide_deg, 2), mu=mu,
                com_height_m=round(h, 4), downhill_edge_m=round(d_down, 4), passed=bool(passed))


def push(library, key, option=None):
    """Push in +x at two heights, one well below and one well above the tipping threshold."""
    probe_model, probe_data, item = _stage(library, key, option)
    _settle(probe_model, probe_data)
    h, d_near, d_far, height = _support_geometry(probe_model, probe_data, item)
    mu = _object_mu(probe_model, item)
    threshold = d_far / mu
    rows, passed = [], True
    # The slide push must hit the object: for a flat item (a 3 cm tray) 0.4 x threshold passes over it.
    for z, expected in ((min(.4 * threshold, .5 * height), "slide"), (min(1.8 * threshold, .9 * height), "tip")):
        if expected == "tip" and z <= 1.15 * threshold:
            rows.append(dict(push_height_m=round(z, 4), expected="tip", event="n/a (object too short to tip by pushing)"))
            continue
        if expected == "slide" and z < .004:
            continue
        model, data, item = _stage(library, key, option, paddle_z=z + 1e-4)
        _settle(model, data)
        paddle = model.body("paddle").mocapid[0]
        low, _ = _bounds(model, data, item)["collision"]
        # Start just touching and accelerate gently (quasi-static push, as the theory assumes).
        data.mocap_pos[paddle] = [low[0] - .004 - .0005, 0, z + 1e-4]
        start = data.xpos[item].copy()
        event, dt = None, model.opt.timestep
        for i in range(int(4. / dt)):  # speed ramps 0 -> 3 cm/s over 1 s, then holds
            data.mocap_pos[paddle][0] += min(1., i * dt) * .03 * dt
            mujoco.mj_step(model, data)
            up = data.xmat[item].reshape(3, 3)[:, 2]
            lean = degrees(np.arccos(np.clip(up[2], -1, 1)))
            if lean > 2 * EVENT_TIP_DEG:
                event = "tip" if up[0] > 0 else "tip backwards"
                break
        if event is None:
            moved = data.xpos[item][0] - start[0]
            event = "slide" if moved > .03 else "no motion"
        rows.append(dict(push_height_m=round(z, 4), expected=expected, event=event))
        passed &= event == expected
    return dict(threshold_height_m=round(threshold, 4), mu=mu, far_edge_m=round(d_far, 4), trials=rows,
                passed=bool(passed))


def drop(library, key, option=None):
    model, data, item = _stage(library, key, option)
    data.qpos[2] += .30
    mujoco.mj_forward(model, data)
    z_rest = data.qpos[2] - .30
    apex, touched, settle_t, dt = 0., False, None, model.opt.timestep
    for i in range(int(3. / dt)):
        mujoco.mj_step(model, data)
        if data.ncon:
            touched = True
        if touched:
            apex = max(apex, data.qpos[2] - z_rest)
        speed = np.linalg.norm(data.qvel[:6])
        if touched and settle_t is None and speed < .005:
            settle_t = (i + 1) * dt
        elif speed >= .005:
            settle_t = None
    up = data.xmat[item].reshape(3, 3)[:, 2]
    return dict(rebound_m=round(float(apex), 4), settled_after_s=None if settle_t is None else round(settle_t, 3),
                upright_after=bool(up[2] > np.cos(np.radians(10))), report_only=True)


def rest(library, key, option=None):
    model, data, item = _stage(library, key, option)
    _settle(model, data, .5)
    pos, quat = data.xpos[item].copy(), data.xquat[item].copy()
    _settle(model, data, 3.)
    err = np.empty(3)
    mujoco.mju_subQuat(err, data.xquat[item], quat)
    drift = float(np.linalg.norm(data.xpos[item] - pos))
    return dict(drift_m=round(drift, 6), rotation_deg=round(degrees(np.linalg.norm(err)), 4),
                passed=bool(drift < .0005 and degrees(np.linalg.norm(err)) < .5))


def scene_option(path):
    node = ET.parse(path).getroot().find("option")
    return {} if node is None else {k: v for k, v in node.attrib.items() if k in ("cone", "impratio", "noslip_iterations")}


def probe(library, key, option=None):
    result = dict(asset=key, mujoco=mujoco.__version__, option=option or {},
                  tilt=tilt(library, key, option), push=push(library, key, option),
                  drop=drop(library, key, option), rest=rest(library, key, option))
    result["passed"] = all(result[k]["passed"] for k in ("tilt", "push", "rest"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("library", type=Path)
    parser.add_argument("--scene", type=Path, help="copy cone / impratio / noslip_iterations from this scene")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--max-size", type=float, default=.35,
                        help="skip assets larger than this (m): racks, carts and rooms are fixtures, not loose objects")
    args = parser.parse_args()
    library = AssetLibrary(args.library)
    option = scene_option(args.scene) if args.scene else {}
    ok = True
    for meta in sorted(args.library.glob("*/meta.yaml")):
        key = meta.parent.name
        if args.only and key not in args.only:
            continue
        if max(library.meta(key)["dimensions_m"]) > args.max_size:
            print(f"{key:14s} skip (fixture, larger than {args.max_size} m)")
            continue
        result = probe(library, key, option)
        (meta.parent / "physics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        t, p, d, r = result["tilt"], result["push"], result["drop"], result["rest"]
        print(f"{key:14s} {'PASS' if result['passed'] else 'FAIL'}  "
              f"tilt {t['event']}@{t['at_deg']}° (theory {t['expected_event']}@{t['expected_deg']}°)  "
              f"push thr {p['threshold_height_m']} m {[(x['push_height_m'], x['event']) for x in p['trials']]}  "
              f"drop rebound {d['rebound_m']} m upright={d['upright_after']}  rest drift {r['drift_m']} m", flush=True)
        ok &= result["passed"]
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
