import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

pytest.importorskip("mujoco")
import numpy as np
from PIL import Image

from rrl.judge import judge
from rrl.runner import run_episode
from rrl.subjects import Subject
from rrl.subjects.scripted import DeclareDone, JointWave, Noop, Scripted
from rrl.task import load_task
from rrl.trace import read_trace

TASK = Path(__file__).resolve().parents[1] / "tasks/smoke_pick_v0"


def play(tmp_path, subject, task_dir=TASK):
    path = run_episode(task_dir, subject, "table_a", 0, tmp_path / "traces")
    trace = read_trace(path)
    result = judge(load_task(task_dir), trace)
    assert trace.end["reason"] == result["reason"], trace.end
    assert json.loads((path.parent / "online-verdict.json").read_text()) == result
    timing = json.loads((path.parent / "timing.json").read_text())
    assert timing["n_frames"] == len(trace.frames) and timing["n_decisions"] == len(trace.decisions)
    assert 0 <= timing["render_s"] + timing["judge_s"] <= timing["wall_s"]
    return path, trace, result


@pytest.mark.parametrize("factory,reason", [(Noop, "budget_exhausted"), (DeclareDone, "subject_done"),
                                            (JointWave, "budget_exhausted")])
def test_scripted_stopping(tmp_path, factory, reason):
    _, tr, result = play(tmp_path, factory())
    task = load_task(TASK)
    assert result["valid"] and not result["success"] and result["reason"] == reason
    recipes = yaml.safe_load((TASK / "solutions.yaml").read_text())
    recipe = next(row for row in task.wrong_solutions if recipes[row["path"].split("#")[1]]["subject"] == factory.name)
    assert all(not result["conditions"][key]["at_end"] for key in recipe["expected_failures"])
    assert tr.header["subject"] == dict(name=factory.name, type="scripted", privileged=True)
    assert tr.frames[0]["sim_time"] == 0 and len(tr.frames) > 1
    if factory is DeclareDone:
        assert len(tr.decisions) == 1 and tr.decisions[0]["subject_done"]
        assert tr.frames[-1]["sim_time"] == task.hold_s
    else:
        assert len(tr.decisions) == task.budget["max_decisions"]
        assert result["budget_limits"] == ["max_decisions"]
    if factory is JointWave:
        joint = next(iter(tr.decisions[0]["action"]["joints"]))
        measured = [d["input"]["proprioception"]["joints"][joint] for d in tr.decisions]
        assert max(measured) - min(measured) > .10


class CameraPolicy(Subject):
    name = "camera-policy"

    def act(self, obs):
        assert set(obs) == {"instruction", "sim_time", "feedback", "images", "proprioception", "spec"}
        assert set(obs["spec"]) == {"control_mode", "control_period_s", "base_body", "base_to_world", "arms",
                                    "joint_limits", "cameras", "budget"}
        assert set(obs["proprioception"]) == {"joints", "grippers"}
        assert not hasattr(self, "env")
        if obs["feedback"] is None:
            self.rgb = obs["images"]["head"].copy()
            obs["images"]["head"].fill(0)
            obs["instruction"] = "modified in subject"
            return {"query_success": True}
        assert not obs["feedback"]["ok"] and "error" in obs["feedback"] and obs["sim_time"] == 0
        return {"done": True}


def test_policy_input_archive_and_rejection(tmp_path):
    policy = CameraPolicy()
    path, tr, verdict = play(tmp_path, policy)
    assert verdict["valid"] and verdict["reason"] == "subject_done"
    assert not tr.header["subject"]["privileged"]
    decision = tr.decisions[0]
    assert decision["action"] == {"query_success": True} and not decision["feedback"]["ok"]
    assert decision["input"]["instruction"] == load_task(TASK).instruction
    snapshot = decision["input"]
    head = snapshot["images"][snapshot["image_cameras"].index("head")]
    np.testing.assert_array_equal(np.asarray(Image.open(path.parent / head)), policy.rgb)


class Crash(Subject):
    name = "crash"

    def act(self, observation):
        raise RuntimeError("adapter crashed")


class Diverge(Scripted):
    name = "diverge"

    def act(self, observation):
        self.env.data.qvel[0] = np.nan
        return {"duration_s": 0.02}


@pytest.mark.parametrize("subject,kind", [(Crash, "subject_crash"), (Diverge, "sim")])
def test_faults(tmp_path, subject, kind):
    _, tr, result = play(tmp_path, subject())
    assert not result["valid"] and result["fault_kind"] == kind
    if kind == "subject_crash":
        assert tr.end["failed_decision"]["input"]["images"] and not tr.decisions


def test_bad_manifest_never_calls_subject(tmp_path):
    task_dir = tmp_path / "task"
    shutil.copytree(TASK, task_dir)
    path = task_dir / "init_states.json"
    data = json.loads(path.read_text())
    data["table_a"]["hash"] = "bad-hash"
    path.write_text(json.dumps(data))
    _, tr, result = play(tmp_path, Crash(), task_dir)
    assert result["fault_kind"] == "sim" and not tr.decisions and not tr.frames
    assert tr.header["init_state_hash"] == load_task(TASK).init_states["table_a"]


def test_success_interrupts_action_on_judged_frame(tmp_path):
    # Isolate runner C8 on real physics with a criterion satisfied at rest.
    task_dir = tmp_path / "task"
    shutil.copytree(TASK, task_dir)
    path = task_dir / "task.yaml"
    task = yaml.safe_load(path.read_text())
    task["success"] = {"all": ["released"], "hold_s": .06}
    for recipe in task["wrong_solutions"]:
        recipe["expected_failures"] = ["released"]
    path.write_text(yaml.safe_dump(task, allow_unicode=True))
    _, tr, result = play(tmp_path, JointWave(), task_dir)
    assert result["success"] and result["success_time"] == tr.frames[-1]["sim_time"] == .06
    assert len(tr.decisions) == 1 and tr.decisions[0]["action"]["duration_s"] > .06


def test_render_fault_is_infra(tmp_path, monkeypatch):
    def broken_renderer(*args):
        raise OSError("render failed")
    monkeypatch.setattr("rrl.runner.Renderer.render", broken_renderer)
    _, tr, result = play(tmp_path, Noop())
    assert result["fault_kind"] == "infra" and not tr.decisions


@pytest.mark.parametrize("cost,limit,sim_s", [(0.0, "max_sim_s", 2.0), (1.0, "max_cost_usd", .02),
                                               (1.1, "max_cost_usd", 0.0)])
def test_time_and_priced_decisions_respect_budget(tmp_path, cost, limit, sim_s):
    class Billed(Subject):
        name = "billed"
        usage = dict(input_tokens=1, output_tokens=1, usd=cost, price_version="test")

        def act(self, observation):
            return {"duration_s": .02 if cost else 3.0}

    _, tr, verdict = play(tmp_path, Billed())
    assert verdict["valid"] and verdict["budget_limits"] == [limit]
    assert len(tr.decisions) == 1 and tr.frames[-1]["sim_time"] == sim_s


def test_public_batch_reports_both_states(tmp_path):
    subprocess.run([sys.executable, "-m", "rrl", "run-batch", "--task", str(TASK), "--subject",
                    "declare_done", "--init-states", "all", "--repeats", "1", "--workers", "2",
                    "-o", str(tmp_path)], check=True)
    report = json.loads((tmp_path / "report.json").read_text())
    traces = list(tmp_path.rglob("*.jsonl"))
    assert len(traces) == 2 and (tmp_path / "report.md").is_file()
    assert {read_trace(p).header["init_state"] for p in traces} == set(load_task(TASK).init_states)
    assert all(str(p.relative_to(tmp_path)) in json.dumps(report) for p in traces)
