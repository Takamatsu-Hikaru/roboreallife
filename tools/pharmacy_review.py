"""Render the S1b review images from the distributed manifest on the simulation node."""

import argparse
import itertools
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image

from rrl.sim.env import Env
from rrl.sim.render import Renderer


def target_bounds(env, calibration):
    name = env.task.target
    half_size = np.asarray(env.task.half_extents[name])
    local = np.array(list(itertools.product((-1, 1), repeat=3))) * half_size
    body = env.data.body(name)
    world = body.xpos + local @ body.xmat.reshape(3, 3).T
    homogeneous = np.column_stack([world, np.ones(len(world))])
    camera = np.linalg.solve(calibration["camera_to_world"], homogeneous.T)
    uvz = calibration["intrinsics"] @ camera[:3]
    if np.any(uvz[2] <= 0):
        raise ValueError("target behind head camera")
    uv = uvz[:2] / uvz[2]
    lower = np.floor(uv.min(axis=1)).astype(int)
    upper = np.ceil(uv.max(axis=1)).astype(int) + 1
    if np.any(lower < 0) or np.any(upper > [calibration["width"], calibration["height"]]):
        raise ValueError(f"head frame clips target at {lower}, {upper}")
    return [*map(int, lower), *map(int, upper)]


def review(task_dir, output):
    output.mkdir(parents=True, exist_ok=True)
    env = Env(task_dir)
    manifest = json.loads(env.manifest_path.read_text())
    # Select actual examples from the two outermost occupied slots and the middle.
    slots = {}
    for state, entry in manifest.items():
        y = entry["objects"][env.task.target][1]
        slots.setdefault(y, state)
    occupied = [slots[y] for y in sorted(slots)]
    names = [occupied[0], occupied[len(occupied) // 2], occupied[-1]]
    if len(set(names)) != 3:
        raise ValueError("review requires three distinct target slots")
    renderer = Renderer(env, "filament")
    renderer.cameras = renderer.cameras | {"overview": {"width": 1120, "height": 720}}
    rows = {}
    try:
        for i, name in enumerate(names):
            digest = env.reset(name)
            rgb = renderer.render("head")
            frame = Image.fromarray(rgb)
            frame.save(output / f"head-{name}.png")
            bounds = target_bounds(env, renderer.specs()["head"])
            rows[name] = {"hash": digest, "bbox_xyxy": bounds}
            if i == 1:
                crop = frame.crop(bounds)
                crop.resize((crop.width * 5, crop.height * 5), Image.Resampling.NEAREST).save(
                    output / "target-crop-5x.png")
                overview = renderer.render("overview")
                if not np.array_equal(overview, renderer.render("overview")):
                    raise RuntimeError("overview changed at a frozen state")
                Image.fromarray(overview).save(output / "overview.png")
    finally:
        renderer.close()

    timings = {}
    frame_ms = {}
    calibration = None
    for backend in ("filament", "osmesa"):
        renderer = Renderer(env, backend)
        try:
            specs = renderer.specs()
            if calibration is not None and specs != calibration:
                raise ValueError("camera calibration differs between the fast backends")
            calibration = specs
            initial = {camera: renderer.render(camera) for camera in renderer.cameras}
            samples = {camera: [] for camera in renderer.cameras}
            for _ in range(5):
                for camera, first in initial.items():
                    start = perf_counter()
                    frame = renderer.render(camera)
                    samples[camera].append((perf_counter() - start) * 1000)
                    if not np.array_equal(first, frame) or frame.std() < 8:
                        raise RuntimeError(f"invalid {backend} {camera} frame")
            timings[backend] = {camera: round(float(np.median(t)), 2) for camera, t in samples.items()}
            frame_ms[backend] = {camera: [round(t, 2) for t in values] for camera, values in samples.items()}
        finally:
            renderer.close()
    evidence = {"assets_sha256": env.asset_version, "filament_render_scale": env.scene.get("render_scale", 1),
                "head_frames": rows, "crop_source": names[1], "crop_scale": 5,
                "warm_median_ms": timings, "frame_ms": frame_ms,
                "timing_state": names[-1], "samples_per_camera": 5}
    (output / "render.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, default=Path("tasks/pharmacy_pick_v0"))
    parser.add_argument("--out", type=Path, default=Path("out/S1b/review"))
    args = parser.parse_args()
    review(args.task, args.out)
