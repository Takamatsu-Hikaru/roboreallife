"""The program subject: a separate process that receives observations (images as PNG) and returns actions."""

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from rrl.subjects.loader import subject_factory
from rrl.subjects.program import Program

KIT = Path(__file__).resolve().parents[1] / "candidate_kit"


def write_program(tmp_path, body, manifest="entry: program.py\ncontrol_mode: ee_position\nact_timeout_s: 20\n"):
    (tmp_path / "program.yaml").write_text(manifest, encoding="utf-8")
    (tmp_path / "rrl_client.py").write_text((KIT / "rrl_client.py").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "program.py").write_text(body, encoding="utf-8")
    return tmp_path


def observation():
    rng = np.random.default_rng(0)
    return {"instruction": "x", "sim_time": 0.0, "feedback": None,
            "proprioception": {"joints": {"head_joint1": 0.1}, "grippers": {"right": 0.0}},
            "spec": {"control_period_s": 0.02},
            "images": {"head": rng.integers(0, 255, (48, 64, 3), dtype=np.uint8),
                       "right_wrist": rng.integers(0, 255, (24, 32, 3), dtype=np.uint8)}}


ECHO = """
import os, sys
from rrl_client import run
class Policy:
    def __init__(self, seed): self.seed = seed
    def act(self, obs):
        print("stray print goes to stderr")
        head = obs["images"]["head"]
        return {"duration_s": 0.02, "echo": [int(head[3, 5, 1]), list(head.shape), self.seed,
                sorted(obs["images"]), "RRL_ROOT" in os.environ, "PYTHONPATH" in os.environ]}
run(Policy)
"""


def test_program_receives_images_and_answers(tmp_path, monkeypatch):
    monkeypatch.setenv("RRL_ROOT", "/secret")
    subject = Program(write_program(tmp_path, ECHO))
    assert subject.control_mode == "ee_position" and subject.type == "policy"
    subject.reset(np.random.default_rng(1))
    obs = observation()
    action = subject.act(obs)
    pixel, shape, seed, cameras, has_root, has_path = action["echo"]
    assert pixel == int(obs["images"]["head"][3, 5, 1]) and shape == [48, 64, 3]
    assert isinstance(seed, int) and cameras == ["head", "right_wrist"]
    assert not has_root and not has_path          # the benchmark's paths are not passed on


def test_program_crash_and_bad_reply_are_reported(tmp_path):
    subject = Program(write_program(tmp_path, "import sys\nsys.stdin.readline()\nprint('not json')\n"))
    with pytest.raises(Exception, match="not JSON"):
        subject.reset(np.random.default_rng(1))
    crash = Program(write_program(tmp_path, "raise SystemExit('boom')\n"))
    with pytest.raises(RuntimeError, match="program exited"):
        crash.reset(np.random.default_rng(1))


def test_loader_builds_a_program_factory(tmp_path):
    write_program(tmp_path, ECHO)
    factory = subject_factory(".", f"program:{tmp_path}")
    subject = factory()
    assert isinstance(subject, Program) and not hasattr(subject, "env")
