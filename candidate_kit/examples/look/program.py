"""Interface check: turn the head left and right, save every camera image it receives, list the
observation fields, then declare done. Proves the three cameras and the calibration arrive."""

import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # rrl_client.py lives in candidate_kit/
from rrl_client import run  # noqa: E402

OUT = Path("look_out")


class Policy:
    def __init__(self, seed):
        self.step = 0
        OUT.mkdir(exist_ok=True)

    def act(self, obs):
        for name, pixels in obs["images"].items():
            Image.fromarray(pixels).save(OUT / f"{self.step:02d}_{name}.png")
        if self.step == 0:
            summary = {k: sorted(v) if isinstance(v, dict) else type(v).__name__ for k, v in obs.items()}
            summary["image_shapes"] = {n: list(p.shape) for n, p in obs["images"].items()}
            (OUT / "observation_fields.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
            (OUT / "spec.json").write_text(json.dumps(obs["spec"], indent=1), encoding="utf-8")
        self.step += 1
        poses = [{"joints": {"head_joint1": .5}, "duration_s": .6},
                 {"joints": {"head_joint1": -.5}, "duration_s": .8},
                 {"joints": {"head_joint1": 0.}, "duration_s": .6}]
        return poses[self.step - 1] if self.step <= len(poses) else {"done": True}


run(Policy)
