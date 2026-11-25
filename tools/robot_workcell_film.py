"""Render an observer-camera film of a recorded RRL controller trajectory."""

import argparse
from contextlib import closing
from pathlib import Path

import numpy as np
from PIL import Image

from rrl.sim.control import Controller
from rrl.sim.env import Env
from rrl.sim.render import Renderer
from rrl.trace import read_trace


def film(task, trace, output, camera, fps):
    env = Env(task)
    if env.asset_version != trace.header["versions"]["assets"]:
        raise ValueError("The recorded and loaded scene revisions differ")
    if env.reset(trace.header["init_state"]) != trace.header["init_state_hash"]:
        raise ValueError("The recorded and loaded initial states differ")
    control = Controller(env, trace.header["control_mode"])
    env.scene["cameras"][camera] = {"width": 960, "height": 540}
    output.mkdir(parents=True)
    index = 0
    half_step = env.model.opt.timestep / 2
    final = trace.frames[-1]
    target_time = final["sim_time"]

    with closing(Renderer(env)) as renderer:
        def sample():
            nonlocal index
            if env.data.time + half_step >= index / fps:
                Image.fromarray(renderer.render(camera)).save(output / f"{index:04d}.jpg", quality=93)
                index += 1
            return env.data.time + half_step >= target_time

        sample()
        for i, decision in enumerate(trace.decisions):
            if decision.get("subject_done"):
                break
            if i + 1 < len(trace.decisions):
                target_time = trace.decisions[i + 1]["sim_time"]
            else:
                target_time = final["sim_time"]
            result = control.execute(decision["action"], sample)
            if not result["ok"]:
                raise ValueError(f"Replay rejected action {i}: {result}")
        target_time = final["sim_time"]
        while env.data.time + half_step < target_time:
            env.step()
            sample()
        for name, obj in final["objects"].items():
            np.testing.assert_allclose(env.data.body(name).xpos, obj["pos"], atol=1e-7, rtol=0)
            np.testing.assert_allclose(env.data.body(name).xquat, obj["quat"], atol=1e-7, rtol=0)
        Image.fromarray(renderer.render(camera)).save(output / f"{index:04d}.jpg", quality=93)
    print(f"{index + 1} frames, {fps} fps, replay matches terminal object poses")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("trace", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--camera", default="overview")
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    if args.fps <= 0:
        parser.error("--fps must be positive")
    film(args.task, read_trace(args.trace), args.output, args.camera, args.fps)


if __name__ == "__main__":
    main()
