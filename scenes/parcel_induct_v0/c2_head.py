"""Save unscaled native head frames and crops for the two waybill-ID tasks."""

from pathlib import Path

from PIL import Image

from rrl.sim.env import Env
from rrl.sim.render import Renderer


def main():
    out = Path("out/review/parcel/head")
    out.mkdir(parents=True, exist_ok=True)
    for task in ("parcel_induct_v0", "parcel_lookalike_v0"):
        env = Env(Path("tasks") / task)
        renderer = Renderer(env)
        try:
            for state in ("table_01", "table_02"):
                env.reset(state)
                frame = Image.fromarray(renderer.render("head"))
                if frame.size != (640, 480):
                    raise ValueError(f"Unexpected native head size {frame.size}")
                frame.save(out / f"{task}-{state}.png")
                frame.crop((407, 48, 631, 202)).save(out / f"{task}-{state}-crop.png")
        finally:
            renderer.close()


if __name__ == "__main__":
    main()
