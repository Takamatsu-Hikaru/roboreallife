"""Read finished attempts and publish both formats from the same episode catalog."""

import json
import os
from pathlib import Path

from rrl.judge import JUDGE_VERSION, judge
from rrl.metrics import aggregate, episode
from rrl.task import Task
from rrl.trace import read_trace
from .markdown import markdown


def write_report(traces_dir: Path, task: Task, out_dir: Path, k: int = 3) -> dict:
    rows = []
    for path in sorted(Path(traces_dir).rglob("*.jsonl")):
        trace = read_trace(path)
        verdict = judge(task, trace)
        try:
            reference = Path(os.path.relpath(path, out_dir))
        except ValueError:  # Different drives on Windows
            reference = path.resolve()
        rows.append(episode(trace, verdict, reference.as_posix()))
    if not rows:
        raise ValueError(f"no .jsonl traces in {traces_dir}")
    data = {"task_id": task.id, "task_version": task.version, "judge_version": JUDGE_VERSION,
            "stages": task.stages, **aggregate(rows, k, task.init_states)}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = markdown(data)
    js = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    (out_dir / "report.md").write_text(md, encoding="utf-8")
    (out_dir / "report.json").write_text(js + "\n", encoding="utf-8")
    return data
