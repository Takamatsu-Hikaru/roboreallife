"""Render the subject's head camera and the overview camera for a few initial states of any task.

    python tools/scene_review.py tasks/store_restock_v0 -o out/review/store_restock_v0 [--states 2]
"""

import argparse
from pathlib import Path

from PIL import Image

from rrl.sim.env import Env
from rrl.sim.render import Renderer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument("--states", type=int, default=2)
    parser.add_argument("--extra", nargs="*", default=["overview"], help="non-subject cameras in the scene MJCF")
    args = parser.parse_args()
    env = Env(args.task)
    args.out.mkdir(parents=True, exist_ok=True)
    for name in args.extra:  # scene cameras rendered at a larger review size
        env.scene["cameras"].setdefault(name, {"width": 960, "height": 640})
    renderer = Renderer(env)
    try:
        for init in list(env.task.init_states)[:args.states]:
            env.reset(init)
            for camera in [*env.task.scene["cameras"], *args.extra]:
                Image.fromarray(renderer.render(camera)).save(args.out / f"{init}_{camera}.png")
                print("wrote", args.out / f"{init}_{camera}.png")
    finally:
        renderer.close()


if __name__ == "__main__":
    main()
