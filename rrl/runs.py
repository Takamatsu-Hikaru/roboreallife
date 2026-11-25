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


def _task_info(task, path):
    info = dict(id=task.id, version=task.version, level=getattr(task, "level", None), path=path)
    if track := getattr(task, "track", None):
        info["track"] = track
    return info


def manifest(task, args, states, started):
    return dict(run_id=Path(args.out_dir).name, created_utc=started, finished_utc=now(),
                task=_task_info(task, str(args.task)),
                subject=args.subject, init_states=states, repeats=args.repeats, workers=args.workers,
                versions=dict(code=revision(), rrl=__version__, judge=JUDGE_VERSION,
                              simulator=f"MuJoCo {mujoco.__version__}"),
                host=os.uname().nodename if hasattr(os, "uname") else os.environ.get("COMPUTERNAME", "unknown"))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def backfill(run_dir, task):
    """Manifest for a run made before manifests existed, rebuilt from its report and trace headers."""
    run_dir = Path(run_dir)
    headers = []
    for path in sorted(run_dir.glob("traces/*/trace.jsonl")):
        with open(path, encoding="utf-8") as stream:
            headers.append(json.loads(stream.readline()))
    check_ids = {(h["task_id"], h["task_version"]) for h in headers}
    if check_ids != {(task.id, task.version)}:
        raise ValueError(f"{run_dir.name}: traces are for {sorted(check_ids)}, not {task.id} {task.version}")
    report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    created = datetime.fromtimestamp((run_dir / "report.json").stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
    return dict(run_id=run_dir.name, created_utc=created, finished_utc=created, backfilled=True,
                task=_task_info(task, None),
                subject=sorted({h["subject"]["name"] for h in headers})[0] if headers else None,
                init_states=sorted({h["init_state"] for h in headers}),
                repeats=max((h["repeat_index"] for h in headers), default=0) + 1, workers=None,
                versions=dict(code="unknown (run predates manifests)", rrl=headers[0]["versions"]["rrl"] if headers else None,
                              judge=report.get("judge_version"), simulator=headers[0]["versions"]["simulator"] if headers else None),
                host=None)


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


def main():
    """python -m rrl.runs backfill <run_dir> --task <task_dir>: manifest, index line and timelines."""
    import argparse

    from rrl.judge.timeline import write_timeline
    from rrl.task import load_task
    from rrl.trace import read_trace

    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["backfill"])
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--task", type=Path, required=True)
    args = parser.parse_args()
    task = load_task(args.task, verify_basis=False)
    if (args.run_dir / "manifest.json").exists():
        raise SystemExit(f"{args.run_dir.name}: already has a manifest")
    meta = backfill(args.run_dir, task)
    meta["task"]["path"] = str(args.task)
    for episode in sorted(p.parent for p in args.run_dir.glob("traces/*/trace.jsonl")):
        if not (episode / "timeline.json").exists():
            write_timeline(task, read_trace(episode / "trace.jsonl"), episode)
    print(json.dumps(record(args.run_dir, meta), ensure_ascii=False))


if __name__ == "__main__":
    main()
