"""Replay scored pharmacy episodes into observer GIFs and copy original decision images."""

import argparse
from contextlib import closing
import hashlib
import json
from math import dist
from pathlib import Path
from shutil import copyfile

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from rrl.sim.control import Controller
from rrl.sim.env import Env
from rrl.sim.recorder import Recorder
from rrl.sim.render import Renderer
from rrl.trace import read_trace


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def copy_head_images(trace, source, directory):
    directory.mkdir()
    entries = []
    for decision in trace.decisions:
        obs = decision["input"]
        head = obs["image_cameras"].index("head")
        original = source / obs["images"][head]
        dest = directory / f'{decision["index"]:03d}.png'
        copyfile(original, dest)
        with Image.open(dest) as img:
            camera = obs["spec"]["cameras"]["head"]
            if img.size != (camera["width"], camera["height"]):
                raise ValueError(f"head camera dimensions differ at decision {decision['index']}")
            img.verify()
        entries.append(dict(index=decision["index"], sim_s=decision["sim_time"],
                            file=f"{directory.name}/{dest.name}", source=obs["images"][head],
                            sha256=sha256(dest)))
    return entries


def save_gif(frames, times, path):
    # One palette for the whole scene keeps the shelf and small cartons stable.
    samples = np.linspace(0, len(frames) - 1, min(8, len(frames)), dtype=int)
    strip = Image.new("RGB", (240, len(samples) * 160))
    for i, index in enumerate(samples):
        strip.paste(frames[index].resize((240, 160)), (0, 160 * i))
    palette = strip.quantize(colors=256)
    indexed = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    # GIF delays are integer centiseconds. Include both t=0 and the actual final tick.
    centiseconds = [round(100*t) for t in times]
    delays = [max(1, b-a)*10 for a, b in zip(centiseconds, centiseconds[1:])] + [100]
    indexed[0].save(path, save_all=True, append_images=indexed[1:], duration=delays,
                    optimize=False, loop=0, disposal=1)
    with Image.open(path) as img:
        if img.n_frames != len(frames):
            raise ValueError("encoded GIF lost distinct timestamps")
        for i, duration in enumerate(delays):
            img.seek(i)
            img.load()
            if img.info["duration"] != duration:
                raise ValueError(f"GIF frame {i} has the wrong duration")


def review(task_dir, trace_path, output):
    trace = read_trace(trace_path)
    header = trace.header
    name, state = header["subject"]["name"], header["init_state"]
    out = output / header["episode_id"]
    out.mkdir(parents=True, exist_ok=False)
    env = Env(task_dir)
    digest = env.reset(state)
    if (digest != header["init_state_hash"] or env.asset_version != header["versions"]["assets"]
            or f"MuJoCo {mujoco.__version__}" != header["versions"]["simulator"]):
        raise ValueError("replay model, initial state or MuJoCo version differs from the trace")
    control = Controller(env, header["control_mode"])
    recorder = Recorder(env)
    dt = env.model.opt.timestep
    every = round(.1 / dt)
    if abs(every * dt - .1) > 1e-10:
        raise ValueError("10 fps must land on actual physics ticks")
    end_tick = round(trace.frames[-1]["sim_time"] / dt)
    checked, frames, times = 0, [], []
    origin = trace.frames[0]["objects"]
    max_shift, shifted = 0., None
    font = ImageFont.load_default(size=16)
    with closing(Renderer(env, "filament")) as camera:
        camera.cameras = {**camera.cameras, "overview": {"width": 1120, "height": 720}}
        # A static crop of the observer camera keeps the five front slots, hand
        # and basket together. It has no effect on simulation or subject cameras.
        camera.scale = 1

        def inspect():
            nonlocal checked, max_shift, shifted
            tick = round(env.data.time / dt)
            if checked < len(trace.frames):
                expected = trace.frames[checked]
                if round(expected["sim_time"] / dt) == tick:
                    actual = recorder.sample(expected["wall_time"], force=True)
                    if actual != expected:
                        raise ValueError(f"physics differs from scored evidence at {expected['sim_time']} s")
                    if name == "sweep_neighbor":
                        for obj, pose in expected["objects"].items():
                            delta = dist(origin[obj]["pos"], pose["pos"])
                            if obj != env.task.target and delta > max_shift:
                                max_shift, shifted = delta, obj
                    checked += 1
            if tick % every == 0 or tick == end_tick:
                rgb = camera.render("overview")
                frame = Image.fromarray(rgb).crop((220, 122, 1036, 698))
                # Caption sits below, outside the camera pixels.
                panel = Image.new("RGB", (frame.width, frame.height + 34), "#17202a")
                panel.paste(frame)
                held = trace.frames[checked-1]["holding"]
                ids = {"med_01": "med_01 (0.25 g)", "med_02": "med_02 (0.50 g)"}
                holding = ", ".join(ids.get(obj, obj) for obj in held) or "none"
                label = f"{name}    {state}    {tick * dt:.3f} s     Holding: {holding}"
                if shifted and max_shift >= .020 and name == "sweep_neighbor":
                    label += f"     Peak shift: {shifted}  {max_shift * 100:.1f} cm"
                ImageDraw.Draw(panel).text((12, frame.height + 6), label, font=font, fill="white")
                frames.append(panel)
                times.append(round(tick * dt, 12))
            return tick == end_tick

        inspect()
        for decision in trace.decisions:
            if (round(env.data.time / dt) != round(decision["sim_time"] / dt)
                    or control.proprioception() != decision["input"]["proprioception"]):
                raise ValueError(f"robot state differs at decision {decision['index']}")
            if decision["subject_done"]:
                while round(env.data.time / dt) < end_tick:
                    env.step()
                    inspect()
            elif "feedback" in decision:
                feedback = control.execute(decision["action"], inspect)
                if feedback != decision["feedback"]:
                    raise ValueError(f"action feedback differs at decision {decision['index']}")
    if checked != len(trace.frames) or times[-1] != trace.frames[-1]["sim_time"]:
        raise ValueError("replay did not reach every scored physical state")
    save_gif(frames, times, out/"overview.gif")
    head = copy_head_images(trace, trace_path.parent, out/"head") if name == "reference" else []
    evidence = dict(trace=header["episode_id"], trace_sha256=sha256(trace_path),
                    initial_hash=digest, end=trace.end, frames_verified=checked,
                    decisions_verified=len(trace.decisions), gif_sha256=sha256(out/"overview.gif"),
                    gif_sim_times_s=times, head=head)
    (out/"review.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"{out}: {checked} matching physics frames, {len(times)} GIF frames, {len(head)} head PNGs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path, nargs="+", help="scored episode trace.jsonl files")
    parser.add_argument("--task", type=Path, default=Path("tasks/pharmacy_pick_v0"))
    parser.add_argument("--out", type=Path, default=Path("out/S1c/review"))
    args = parser.parse_args()
    for trace_file in args.traces:
        review(args.task, trace_file, args.out)
