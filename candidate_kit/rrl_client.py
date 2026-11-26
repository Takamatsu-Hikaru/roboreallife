"""Client side of the RoboRealLife program interface. Copy this file into a submission directory.

    from rrl_client import run

    class Policy:
        def __init__(self, seed): ...
        def act(self, obs): return {"duration_s": 0.02}

    run(Policy)

`obs["images"]` arrives as {camera: H x W x 3 uint8 numpy array}; everything else is plain JSON.
Write nothing else to stdout (use stderr for logs): stdout carries the protocol.
"""

import base64
import io
import json
import sys

import numpy as np
from PIL import Image


def decode(observation):
    observation = dict(observation)
    observation["images"] = {name: np.asarray(Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB"))
                             for name, data in observation["images"].items()}
    return observation


def run(policy_factory):
    policy = None
    out = sys.stdout
    sys.stdout = sys.stderr          # stray prints go to the log, not the protocol
    for line in sys.stdin:
        message = json.loads(line)
        if message["type"] == "reset":
            policy = policy_factory(message["seed"])
            reply = {"ready": True}
        elif message["type"] == "observation":
            reply = {"action": policy.act(decode(message["observation"]))}
        else:
            raise ValueError(f"unknown message type {message['type']!r}")
        out.write(json.dumps(reply) + "\n")
        out.flush()
