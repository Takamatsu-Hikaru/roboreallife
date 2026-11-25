"""Film the home scene while executing its normal cartesian actions on Moore."""

import argparse
import json
from pathlib import Path
from time import monotonic

import numpy as np
from PIL import Image

from rrl.sim.control import Controller
from rrl.sim.env import Env
from rrl.sim.recorder import Recorder
from rrl.sim.render import Renderer
from tasks.home_kitchen_demo_v0.reference import Reference

TASK = Path("tasks/home_kitchen_demo_v0")
STATE = "morning_01"
FPS = 24


def run(output, *, film):
    env = Env(TASK)
    env.reset(STATE)
    policy = Reference()
    policy.bind(env)
    policy.reset(env.rng("home-demo"))
    control = Controller(env, policy.control_mode)
    recorder = Recorder(env)
    for camera in ("overview", "review_counter", "review_window"):
        env.scene["cameras"][camera] = {"width": 1280, "height": 720}
    output.mkdir(parents=True, exist_ok=True)
    frame_dir = output / "frames"
    renderer = Renderer(env) if film else None
    if renderer:
        frame_dir.mkdir(exist_ok=True)
    first = env.data.body(env.task.target).xpos.copy()
    highest_while_held = first[2]
    index = 0
    started = monotonic()
    last = None

    def sample():
        nonlocal highest_while_held, index, last
        frame = recorder.sample(monotonic() - started)
        if frame is not None:
            last = frame
            if env.task.target in frame["holding"]:
                highest_while_held = max(highest_while_held, frame["objects"][env.task.target]["pos"][2])
        t = env.data.time
        if renderer and t + env.model.opt.timestep / 2 >= index / FPS:
            if t < 1.3:
                camera = "review_window"
            else:
                camera = "review_counter" if 2.26 <= t < 7.70 else "overview"
            Image.fromarray(renderer.render(camera)).save(frame_dir / f"{index:04d}.jpg", quality=93)
            index += 1

    try:
        sample()
        for decision in range(env.task.budget["max_decisions"]):
            action = policy.act({})
            result = control.execute(action, sample)
            if not result["ok"]:
                raise RuntimeError(f"decision {decision} at {env.data.time:.2f} s: {result['error']}; action={action}")
            if result["done"]:
                break
        else:
            raise RuntimeError("demo did not reach its final action")
    finally:
        if renderer:
            renderer.close()
    mat = env.scene["drying_mat_m"]
    obj = last["objects"][env.task.target]
    pose = np.asarray(obj["pos"])
    tilt = np.degrees(2 * np.arcsin(min(1., np.linalg.norm(obj["quat"][1:3]))))
    state = {
        "initial_xyz_m": first.tolist(),
        "final_xyz_m": pose.tolist(),
        "held_lift_m": float(highest_while_held - first[2]),
        "distance_from_mat_center_m": float(np.linalg.norm(pose[:2] - mat["xy"])),
        "final_tilt_deg": float(tilt),
        "final_speed_m_s": float(np.linalg.norm(obj["lin_vel"])),
        "released": env.task.target not in last["holding"],
        "supported": sorted((env.task.target, "mat_support")) in last["contacts"],
        "sim_s": last["sim_time"],
        "video_fps": FPS,
        "video_frames": index,
    }
    state["success"] = (state["held_lift_m"] > .035 and state["distance_from_mat_center_m"] < .06
                        and state["final_tilt_deg"] < 8 and state["final_speed_m_s"] < .01
                        and state["released"] and state["supported"])
    (output / "action.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(state, indent=2), flush=True)
    return state["success"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--film", action="store_true")
    args = parser.parse_args()
    raise SystemExit(not run(args.output, film=args.film))


if __name__ == "__main__":
    main()
