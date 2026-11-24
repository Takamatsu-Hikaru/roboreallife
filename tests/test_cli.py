import json
import os
from pathlib import Path
import subprocess
import sys

from tests.fixtures.pharmacy import TASK_DIR


def run(module, *args, ok=True):
    proc = subprocess.run([sys.executable, "-m", module, *map(str, args)],
                          cwd=Path(__file__).resolve().parents[1], capture_output=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert proc.returncode == (0 if ok else 2), proc.stderr
    return proc.stdout if ok else proc.stderr


def test_documented_commands(tmp_path: Path):
    traces = tmp_path / "traces"
    report = tmp_path / "report"
    run("tests.fixtures.pharmacy", traces)
    assert json.loads(run("rrl", "validate-task", TASK_DIR))["draft"]
    wrong = traces / "wrong_box.jsonl"
    assert not json.loads(run("rrl", "judge", wrong, "--task", TASK_DIR))["success"]
    assert json.loads(run("rrl", "judge", wrong, "--task", TASK_DIR,
                          "--override", "target=box_b"))["success"]
    assert "unknown override" in run("rrl", "judge", wrong, "--task", TASK_DIR,
                                     "--override", "invalid=1", ok=False)
    run("rrl", "report", traces, "--task", TASK_DIR, "-o", report, "--k", 1)
    data = json.loads((report / "report.json").read_text(encoding="utf-8"))
    group = data["groups"][0]
    assert group["success_ids"] == ["reference"]
    assert len(group["valid_ids"]) == 8 and group["pass_k"]["rate"] == 1 / 8
    assert (report / "report.md").is_file()


def test_compare_finished_reports(tmp_path):
    from rrl.trace import write_trace
    from tests.fixtures.pharmacy import records

    reports = []
    for subject, cases in [
        ("A", ["reference"] * 5 + ["idle"]),
        ("B", ["idle"] * 3 + ["reference", "still_held", "idle"]),
    ]:
        traces, out = tmp_path / subject / "traces", tmp_path / subject / "report"
        traces.mkdir(parents=True)
        for i, case in enumerate(cases):
            eid = f"{subject}-{i}"
            rows = records(case, "shelf_a" if i < 3 else "shelf_b", eid, repeat_index=i % 3, subject=subject)
            if subject == "A" and i == 0:
                failed = {**rows[0], "episode_id": "reset-error", "init_state_hash": "wrong-layout"}
                write_trace(traces / "reset-error.jsonl", [failed, *rows[1:]])
                rows[0]["attempt"] = 2
            write_trace(traces / f"{eid}.jsonl", rows)
        run("rrl", "report", traces, "--task", TASK_DIR, "-o", out)
        reports.append(out / "report.json")

    a = json.loads(reports[0].read_text("utf-8"))
    g = a["groups"][0]
    assert g["n"] == 6 and g["success_rate"] == 5 / 6 and g["pass_k"]["k"] == 3
    assert g["pass_k"]["rate"] == 0.5 and g["retries"][0]["selected_id"] == "A-0"
    assert a["episodes"]["reset-error"]["fault_kind"] == "sim"
    md = reports[0].with_suffix(".md").read_text("utf-8")
    assert "n=6，Wilson 95% CI" in md and "reset-error, A-0 | A-0" in md
    pair = json.loads(run("rrl", "compare", *reports))["paired"][0]
    assert pair["n"] == 6 and (pair["left_only"], pair["right_only"]) == (4, 0)
    assert pair["p_value"] == 0.125 and pair["excluded"] == []
    reports[1].write_text(json.dumps({**a, "judge_version": "older"}), encoding="utf-8")
    assert "judge_version" in run("rrl", "compare", *reports, ok=False)
