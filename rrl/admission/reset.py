"""Verify each settled start independently using the production reset and judge."""

import json
from urllib.parse import quote

import mujoco
import numpy as np

from rrl.judge import judge
from rrl.sim.env import Env
from rrl.sim.recorder import Recorder
from rrl.trace import Trace


def check(ctx):
    env = Env(ctx.task_dir, task=ctx.task)
    model, task = env.model, ctx.task
    settings = ctx.config["reset"]
    supports = env.scene.get(settings.get("supports_field"), {}) | settings.get("supports", {})
    names = set(task.half_extents)
    if set(supports) != names:
        raise ValueError(f"support inventory differs from task objects: {sorted(set(supports) ^ names)}")
    # An object may rest on one geom or on any of a list (e.g. the rollers of a conveyor, or a tote that
    # starts on the conveyor in some initial states and on a stand in others).
    pairs = {(model.geom(geom).id, model.body(obj).id): obj for obj, geoms in supports.items()
             for geom in (geoms if isinstance(geoms, list) else [geoms])}
    up = -model.opt.gravity / np.linalg.norm(model.opt.gravity)
    folder = ctx.out / "reset"
    folder.mkdir(exist_ok=True)
    rows = []
    for state, expected in task.init_states.items():
        row = {"state": state, "expected_hash": expected, "penetration_limit_m": .001, "ok": False}
        rows.append(row)
        try:
            actual = env.reset(state)
            frame = Recorder(env).sample(0, force=True)
            header = dict(task_id=task.id, task_version=task.version, episode_id=state,
                          init_state=state, init_state_hash=actual, control_mode=task.control_modes[0])
            verdict = judge(task, Trace(header, [frame], []))
            loads, worst = {}, None
            for index, contact in enumerate(env.data.contact):
                if worst is None or contact.dist < worst.dist:
                    worst = contact
                if contact.efc_address < 0 or contact.dist > 0:
                    continue
                dot = contact.frame[:3] @ up
                floor, upper = contact.geom if dot >= 0 else contact.geom[::-1]
                obj = pairs.get((floor, model.geom_bodyid[upper]))
                if obj and abs(dot) > .95:
                    force = np.empty(6)
                    mujoco.mj_contactForce(model, env.data, index, force)
                    if force[0] > 0:
                        loads[obj] = loads.get(obj, 0.) + force[0] * abs(dot)
            depth = max(0., -worst.dist) if worst is not None else 0.
            missing = sorted(names - loads.keys())
            evidence = folder / (quote(state, safe="") + ".json")
            evidence.write_text(json.dumps(dict(frame=frame, expected_support=supports,
                upward_normal_force_N=loads, verdict=verdict), allow_nan=False), encoding="utf-8")
            row.update(hash=actual, objects=len(frame["objects"]), supported_objects=len(loads),
                       missing_support=missing, max_penetration_m=depth,
                       deepest_geoms=[model.geom(g).name for g in worst.geom] if worst is not None else [],
                       initial_conditions={n: v["at_end"] for n, v in verdict["conditions"].items()},
                       initially_successful=verdict["success_at_end"], evidence=evidence.relative_to(ctx.out).as_posix(),
                       ok=not missing and depth < row["penetration_limit_m"] and not verdict["success_at_end"])
        except Exception as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
    return rows
