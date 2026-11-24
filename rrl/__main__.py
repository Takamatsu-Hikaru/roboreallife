"""Task validation, simulation, judging and reporting."""

import argparse
import json
import os
from pathlib import Path
import sys

import yaml

from rrl.judge import judge
from rrl.metrics import compare_reports
from rrl.report import write_report
from rrl.schema import check
from rrl.task import load_task
from rrl.trace import read_trace


def main(output=None) -> None:
    parser = argparse.ArgumentParser(prog="python -m rrl")
    modes = parser.add_subparsers(dest="command", required=True)
    modes.add_parser("validate-task").add_argument("task_dir", type=Path)
    admit = modes.add_parser("admit", help="run task admission checks")
    admit.add_argument("--task", type=Path, required=True)
    admit.add_argument("-o", dest="out_dir", type=Path, required=True)
    admit.add_argument("--workers", type=int, default=1)
    admit.add_argument("--instruction-suffix", default="", help="inject an executor input fault for mutation testing")
    scoring = modes.add_parser("judge")
    scoring.add_argument("trace", type=Path)
    scoring.add_argument("--task", type=Path)
    scoring.add_argument("--override", metavar="KEY=VALUE", action="append", default=[])
    report = modes.add_parser("report")
    report.add_argument("traces_dir", type=Path)
    report.add_argument("--task", type=Path, required=True)
    report.add_argument("-o", dest="out_dir", type=Path, required=True)
    report.add_argument("--k", type=int, default=3, help="number of trials in pass^k (default 3)")
    compare = modes.add_parser("compare", help="exact McNemar test on matched trials")
    compare.add_argument("report_a", type=Path)
    compare.add_argument("report_b", type=Path)
    for name in ("run", "run-batch"):
        run = modes.add_parser(name)
        run.add_argument("--task", type=Path, required=True)
        run.add_argument("--subject", required=True)
        run.add_argument("-o", dest="out_dir", type=Path, required=True)
        if name == "run":
            run.add_argument("--init-state", required=True)
            run.add_argument("--repeat", type=int, required=True)
        else:
            run.add_argument("--repeats", type=int, default=1)
            run.add_argument("--init-states", default="all", help="all or comma-separated state IDs")
            run.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    try:
        if args.command == "validate-task":
            task = load_task(args.task_dir)
            result = {"valid": True, "id": task.id, "version": task.version, "draft": task.draft}
        elif args.command == "admit":
            from rrl.admission import admit

            result = admit(args)
        elif args.command == "judge":
            trace = read_trace(args.trace)
            task_id = trace.header["task_id"]
            check(Path(task_id).name == task_id and task_id not in (".", ".."), "invalid task_id")
            task = load_task(args.task or Path("tasks") / task_id)
            overrides = {}
            for assignment in args.override:
                key, sep, value = assignment.partition("=")
                check(bool(key and sep and value) and key not in overrides, f"invalid override: {assignment}")
                overrides[key] = yaml.safe_load(value)
            result = judge(task, trace, overrides)
        elif args.command == "run":
            from rrl.runner import run_episode
            from rrl.subjects.loader import subject_factory

            subject = subject_factory(args.task, args.subject)()
            path = run_episode(args.task, subject, args.init_state, args.repeat, args.out_dir)
            verdict = json.loads(path.with_name("online-verdict.json").read_text(encoding="utf-8"))
            result = {"trace": str(path), "verdict": verdict}
        elif args.command == "run-batch":
            from rrl.batch import run_batch

            run_batch(load_task(args.task), args)
            result = {"markdown": str(args.out_dir / "report.md"), "json": str(args.out_dir / "report.json")}
        elif args.command == "compare":
            result = compare_reports(json.loads(args.report_a.read_text(encoding="utf-8")),
                                     json.loads(args.report_b.read_text(encoding="utf-8")))
        else:
            write_report(args.traces_dir, load_task(args.task), args.out_dir, args.k)
            result = {"markdown": str(args.out_dir / "report.md"), "json": str(args.out_dir / "report.json")}
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), file=output)
        if args.command == "admit" and result["status"] == "FAIL":
            raise SystemExit(1)
    except (ValueError, OSError, yaml.YAMLError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in {"run", "run-batch", "admit"}:
        # Filament's native log also flushes during process exit. Reserve the
        # original stdout for the CLI result and leave diagnostics on stderr.
        with os.fdopen(os.dup(1), "w", encoding="utf-8") as output:
            os.dup2(2, 1)
            main(output)
    else:
        main()
