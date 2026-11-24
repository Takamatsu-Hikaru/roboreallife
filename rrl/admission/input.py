"""Witness what act() receives and compare it with the corresponding saved PNGs."""

import hashlib
import json

import numpy as np
from PIL import Image

from rrl.runner import run_episode
from rrl.subjects import Subject
from rrl.trace import read_trace


class Witness(Subject):
    name = "input_witness"

    def act(self, observation):
        self.text = observation["instruction"]
        self.pixels = {k: hashlib.sha256(v.tobytes()).hexdigest() for k, v in observation["images"].items()}
        return {"done": True}


def check(ctx):
    for label, extra in (("normal", ""), ("tampered", "改")):
        witness = Witness()
        witness.control_mode = ctx.task.control_modes[0]
        path = run_episode(ctx.task_dir, witness, ctx.states[0], 0, ctx.out / label, task=ctx.task,
                           instruction_suffix=ctx.suffix + extra)
        trace = read_trace(path)
        verdict = json.loads(path.with_name("online-verdict.json").read_text(encoding="utf-8"))
        shots = {}
        if trace.decisions:
            obs = trace.decisions[0]["input"]
            for camera, filename in zip(obs["image_cameras"], obs["images"], strict=True):
                png = path.parent / filename
                with Image.open(png) as im:
                    digest = hashlib.sha256(np.asarray(im).tobytes()).hexdigest()
                shots[camera] = dict(path=ctx.link(png), saved=digest, received=witness.pixels.get(camera))
        consistent = (len(trace.decisions) == 1 and witness.text == obs["instruction"]
                      and set(shots) == set(witness.pixels) == set(ctx.task.scene["cameras"])
                      and all(s["saved"] == s["received"] for s in shots.values()))
        expected = ctx.task.instruction + extra
        outcome = ((verdict["fault_kind"] == "infra" and verdict["input_mismatch_decisions"] == [0])
                   if extra else verdict["valid"])
        yield dict(ok=bool(consistent and witness.text == expected and outcome), probe=label,
                   expected=expected, received=getattr(witness, "text", None), reason=verdict["reason"],
                   mismatch=verdict["input_mismatch_decisions"], trace=ctx.link(path), images=shots)
