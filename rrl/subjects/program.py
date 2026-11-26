"""A candidate's own control program, run as a separate process that sees only observations.

The submission is a directory with `program.yaml`:

    entry: program.py           # started as `python -E -s program.py` inside the submission directory
    control_mode: ee_position   # or joint_position
    act_timeout_s: 120          # wall-clock limit per decision (simulation is paused meanwhile)

Wire protocol, one JSON object per line (see candidate_kit/README.md):

    -> {"type": "reset", "seed": <int>}                      <- {"ready": true}
    -> {"type": "observation", "observation": {...}}         <- {"action": {...}}

Images travel as base64 PNG. The child process gets the submission directory as its working directory,
a scrubbed environment (no RRL_ROOT, no PYTHONPATH), `-E` (PYTHON* variables ignored) and `-s` (no user
site). Its own directory stays importable, so a submission can be several modules (`-I` removed it). It never receives the simulator, the task package, the judge or the reference. This is
process isolation only; a container/user sandbox for agent harnesses is SPEC section 12.
"""

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import weakref
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from rrl.schema import check
from . import Subject

PASS_ENV = ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")


def encode_image(pixels):
    buffer = io.BytesIO()
    Image.fromarray(np.asarray(pixels, dtype=np.uint8)).save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def wire_observation(observation):
    """JSON-safe copy of the runner's observation with images as base64 PNG."""
    out = {k: v for k, v in observation.items() if k != "images"}
    out["images"] = {name: encode_image(pixels) for name, pixels in observation["images"].items()}
    return json.loads(json.dumps(out, allow_nan=False))


def _stop(process):
    if process.poll() is None:
        process.kill()
        process.wait(timeout=10)


class Program(Subject):
    type = "policy"

    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        manifest = yaml.safe_load((self.directory / "program.yaml").read_text(encoding="utf-8"))
        self.entry = self.directory / manifest["entry"]
        check(self.entry.is_file() and self.entry.resolve().is_relative_to(self.directory),
              "program.yaml: entry must be a file inside the submission")
        self.control_mode = manifest["control_mode"]
        self.timeout = float(manifest.get("act_timeout_s", 120))
        self.name = manifest.get("name", f"program:{self.directory.name}")
        self.process = None
        self.stderr = None

    def _start(self):
        home = tempfile.mkdtemp(prefix="rrl-program-")
        env = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
        env.update(HOME=home, TMPDIR=home, PYTHONDONTWRITEBYTECODE="1")
        self.stderr = tempfile.TemporaryFile()
        self.process = subprocess.Popen([sys.executable, "-E", "-s", "-u", str(self.entry)], cwd=self.directory,
                                        env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=self.stderr, text=True, encoding="utf-8")
        weakref.finalize(self, _stop, self.process)

    def _call(self, message):
        process = self.process
        process.stdin.write(json.dumps(message, allow_nan=False) + "\n")
        process.stdin.flush()
        reply = []
        reader = threading.Thread(target=lambda: reply.append(process.stdout.readline()), daemon=True)
        reader.start()
        reader.join(self.timeout)
        if reader.is_alive():
            _stop(process)
            raise RuntimeError(f"program did not answer within {self.timeout:.0f} s")
        line = reply[0] if reply else ""
        if not line:
            raise RuntimeError("program exited: " + self._stderr_tail())
        try:
            return json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"program wrote a line that is not JSON: {line[:200]!r}") from exc

    def _stderr_tail(self):
        self.stderr.seek(0)
        return self.stderr.read().decode("utf-8", "replace")[-2000:]

    def reset(self, rng):
        super().reset(rng)
        if self.process is not None:
            _stop(self.process)
        self._start()
        reply = self._call({"type": "reset", "seed": int(rng.integers(2**31))})
        check(reply == {"ready": True}, f"program must answer reset with {{\"ready\": true}}, got {reply!r}")

    def act(self, observation):
        reply = self._call({"type": "observation", "observation": wire_observation(observation)})
        check(isinstance(reply, dict) and set(reply) == {"action"} and isinstance(reply["action"], dict),
              "program must answer an observation with {\"action\": {...}}")
        action = reply["action"]
        if action.get("done") is True:
            _stop(self.process)
        return action
