"""Run bookkeeping: every batch gets a manifest, and its parent directory keeps an index.

    runs/<run_id>/manifest.json   who ran what, with which code, judge, task version and when
    runs/<run_id>/report.json     the batch report (rrl.report)
    runs/<run_id>/traces/<episode_id>/{trace.jsonl, online-verdict.json, timeline.json, images/}
    runs/index.jsonl              one line per finished batch, appended; read by the studio

The code revision comes from the REVISION file that tools/moore.ps1 writes into the synced copy
(the synced copy has no .git), or from git when run inside a checkout.
"""

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import mujoco

from rrl import __version__
from rrl.judge import JUDGE_VERSION

ROOT = Path(__file__).resolve().parents[1]


def revision():
    stamp = ROOT / "REVISION"
    if stamp.exists():
        return stamp.read_text(encoding="utf-8").strip()
    try:
        head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                               capture_output=True, text=True, check=True).stdout.strip()
        return head + ("+dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def manifest(task, args, states, started):
    return dict(run_id=Path(args.out_dir).name, created_utc=started, finished_utc=now(),
                task=dict(id=task.id, version=task.version, level=getattr(task, "level", None), path=str(args.task)),
                subject=args.subject, init_states=states, repeats=args.repeats, workers=args.workers,
                versions=dict(code=revision(), rrl=__version__, judge=JUDGE_VERSION,
                              simulator=f"MuJoCo {mujoco.__version__}"),
                host=os.uname().nodename if hasattr(os, "uname") else os.environ.get("COMPUTERNAME", "unknown"))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record(out_dir, meta):
    """Write the manifest and append a summary line to the parent's index."""
    out_dir = Path(out_dir)
    (out_dir / "manifest.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    groups = [dict(group=g["group"], n=g["n"], success_rate=g.get("success_rate")) for g in report["groups"]]
    line = dict(run_id=meta["run_id"], path=out_dir.name, created_utc=meta["created_utc"], task=meta["task"]["id"],
                task_version=meta["task"]["version"], subject=meta["subject"], judge=meta["versions"]["judge"],
                code=meta["versions"]["code"], groups=groups)
    with open(out_dir.parent / "index.jsonl", "a", encoding="utf-8") as index:
        index.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line
