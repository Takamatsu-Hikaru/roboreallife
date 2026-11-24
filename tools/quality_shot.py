"""Render task cameras from the same reset state with the Mitsuba quality renderer."""

import argparse
import os
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageDraw, ImageFont

from rrl.sim.env import Env
from rrl.sim.quality import render_quality
from rrl.sim.render import Renderer


def _save_comparison(rows, path, backend):
    column_width = max(quality.width for _, _, quality in rows)
    label_height = 34
    gutter = 8
    height = sum(quality.height + label_height + gutter for _, _, quality in rows)
    sheet = Image.new("RGB", (2 * column_width + gutter, height - gutter), (25, 28, 33))
    draw = ImageDraw.Draw(sheet)
    font_path = os.environ.get("RRL_FONT")
    font = ImageFont.truetype(font_path, 18) if font_path else ImageFont.load_default()
    y = 0
    for camera, fast, quality in rows:
        for column, (mode, image) in enumerate(((f"Fast / {backend}", fast), ("Quality / Mitsuba 3", quality))):
            x = column * (column_width + gutter) + (column_width - image.width) // 2
            draw.text((x + 8, y + 6), f"{camera}  |  {mode}", font=font, fill="white")
            sheet.paste(image, (x, y + label_height))
        y += quality.height + label_height + gutter
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--camera", nargs="+", action="extend", required=True,
                        help="one or more mounted or scene camera names")
    parser.add_argument("--spp", type=int, default=64, help="samples per pixel (default: 64)")
    parser.add_argument("-o", "--out", type=Path, required=True,
                        help="PNG path for one camera, output directory for multiple cameras")
    parser.add_argument("--compare", type=Path, metavar="PNG",
                        help="also save the fast PNGs and a side-by-side comparison sheet")
    args = parser.parse_args()
    if args.spp < 1:
        parser.error("--spp must be a positive integer")
    if len(set(args.camera)) != len(args.camera):
        parser.error("camera names must be distinct")

    env = Env(args.task)
    cameras = {name for i in range(env.model.ncam) if (name := env.model.camera(i).name)}
    for name in args.camera:
        if name not in cameras:
            parser.error(f"unknown camera {name!r}; available: {', '.join(sorted(cameras))}")
    if len(args.camera) == 1:
        paths = [args.out]
    else:
        if any(Path(name).name != name or name in (".", "..") for name in args.camera):
            parser.error("camera names used as output filenames cannot contain path components")
        paths = [args.out / f"{name}.png" for name in args.camera]
    fast_paths = [path.with_name(f"{path.stem}_fast.png") for path in paths]
    if args.compare:
        outputs = {path.resolve() for path in [*paths, *fast_paths, args.compare]}
        if len(outputs) != 2 * len(paths) + 1:
            parser.error("quality, fast and comparison outputs must have distinct paths")

    for name in args.camera:
        # Use the repository's standard review resolution for cameras defined only in MJCF.
        env.scene["cameras"].setdefault(name, {"width": 960, "height": 640})
    init = next(iter(env.task.init_states))
    env.reset(init)
    print(f"initial state: {init}", flush=True)
    renderer = Renderer(env) if args.compare else None
    if renderer is not None and renderer.backend == "osmesa":
        offscreen = env.model.vis.global_
        offscreen.offwidth = max(config["width"] for config in env.scene["cameras"].values())
        offscreen.offheight = max(config["height"] for config in env.scene["cameras"].values())
    rows = []
    try:
        for name, path, fast_path in zip(args.camera, paths, fast_paths, strict=True):
            started = perf_counter()
            rgb = render_quality(env, name, spp=args.spp)
            elapsed = perf_counter() - started
            quality = Image.fromarray(rgb)
            path.parent.mkdir(parents=True, exist_ok=True)
            quality.save(path)
            print(f"{name}: {quality.width}x{quality.height}, {args.spp} spp, {elapsed:.2f} s CPU render -> {path}",
                  flush=True)
            if renderer is not None:
                fast = Image.fromarray(renderer.render(name))
                fast.save(fast_path)
                rows.append((name, fast, quality))
    finally:
        if renderer is not None:
            renderer.close()
    if renderer is not None:
        _save_comparison(rows, args.compare, renderer.backend)
        print(f"wrote {args.compare}", flush=True)


if __name__ == "__main__":
    main()
