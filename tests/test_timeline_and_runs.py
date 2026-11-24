import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from rrl import runs
from rrl.judge import judge
from rrl.judge.timeline import timeline
from rrl.task import load_task
from rrl.trace import read_trace, write_trace
from tests.fixtures.pharmacy import TASK_DIR, records, task_data


@pytest.fixture(scope="module")
def task():
    return load_task(TASK_DIR)


@pytest.mark.parametrize("case", [None, *[w["path"].split("#")[1] for w in task_data()["wrong_solutions"]]])
def test_timeline_agrees_with_the_verdict(task, tmp_path, case):
    path = tmp_path / "episode.jsonl"
    write_trace(path, records(case=case) if case else records())
    trace = read_trace(path)
    verdict, spans = judge(task, trace), timeline(task, trace)
    for name, result in verdict["conditions"].items():
        intervals = spans["conditions"][name]
        assert (intervals[0]["start_frame"] if intervals else None) == result["evidence_frame"], name
        last = len(trace.frames) - 1
        assert bool(intervals and intervals[-1]["end_frame"] == last) == result["at_end"], name
        for a, b in zip(intervals, intervals[1:]):
            assert b["start_frame"] > a["end_frame"] + 1  # disjoint and separated by a false frame


def test_level_defaults_to_l1_and_is_validated(task, tmp_path):
    assert task.level == "L1"  # the fixture omits the field
    repo = Path(TASK_DIR).parents[3]
    for name in ("store_restock_v0", "parcel_induct_v0", "bolt_sort_v0", "pharmacy_pick_v0"):
        assert load_task(repo / "tasks" / name, verify_basis=False).level == "L1"
    package = tmp_path / "pkg"
    shutil.copytree(TASK_DIR, package)
    data = task_data()
    data["level"] = "L9"
    (package / "task.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="level"):
        load_task(package, verify_basis=False)


def test_batch_record_writes_manifest_and_appends_index(tmp_path):
    out = tmp_path / "runs" / "demo_run"
    out.mkdir(parents=True)
    (out / "report.json").write_text(json.dumps({"groups": [{"group": ["ee_position", "scripted", "reference"],
                                                              "n": 2, "success_rate": 1.0}]}), encoding="utf-8")
    task = SimpleNamespace(id="t", version="0.1.0", level="L2")
    args = SimpleNamespace(out_dir=out, task="tasks/t", subject="reference", repeats=1, workers=1)
    for _ in range(2):
        line = runs.record(out, runs.manifest(task, args, ["a", "b"], runs.now()))
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["task"] == {"id": "t", "version": "0.1.0", "level": "L2", "path": "tasks/t"}
    assert manifest["versions"]["judge"] and manifest["versions"]["code"]
    rows = (tmp_path / "runs" / "index.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 2 and json.loads(rows[-1]) == line and line["groups"][0]["success_rate"] == 1.0
