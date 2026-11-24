"""Try head yaw/pitch/fovy combinations after reset and save one head-camera image per combination.

    python -m tools.head_probe tasks/store_restock_v0 -o out/probe/head --yaw -0.3 -0.5 --pitch 0 0.2 --fovy 68
"""

import argparse
import itertools
from pathlib import Path

import mujoco
from PIL import Image

from rrl.sim.env import Env
from rrl.sim.render import Renderer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument("--yaw", type=float, nargs="+", required=True)
    parser.add_argument("--pitch", type=float, nargs="+", default=[0.0])
    parser.add_argument("--fovy", type=float, nargs="+", default=[None])
    args = parser.parse_args()
    env = Env(args.task)
    args.out.mkdir(parents=True, exist_ok=True)
    init = next(iter(env.task.init_states))
    m, d = env.model, env.data
    cam = m.camera("head").id
    base_fovy = float(m.cam_fovy[cam])
    renderer = Renderer(env)
    try:
        for yaw, pitch, fovy in itertools.product(args.yaw, args.pitch, args.fovy):
            env.reset(init)
            d.joint("head_joint1").qpos[0] = yaw
            d.joint("head_joint2").qpos[0] = pitch
            m.cam_fovy[cam] = fovy or base_fovy
            mujoco.mj_forward(m, d)
            name = f"yaw{yaw:+.2f}_pitch{pitch:+.2f}_fov{m.cam_fovy[cam]:.0f}.png"
            Image.fromarray(renderer.render("head")).save(args.out / name)
            print("wrote", name, "camera at", d.cam_xpos[cam].round(3).tolist())
    finally:
        renderer.close()


if __name__ == "__main__":
    main()
