"""Run independent admission checks and publish both human and machine evidence."""

import hashlib
import json
from pathlib import Path

from rrl.schema import check
from rrl.task import _yaml
from rrl.task.basis import concordance
from . import gates, input, pairs, physics, replay, reset
from .episodes import Context


CHECKS = {"basis": "1　题面与裁判依据", "pairs": "2　合法变体与错解", "input": "3　考生实收观测",
          "reset": "4　正式初态复位", "replay": "5　跨进程与前序历史", "physics": "6　编译物理参数",
          "noop": "基本关卡 · 不动策略", "reference": "基本关卡 · 全初态参考解", "anti_cheat": "C18　反作弊"}


def _result(rows):
    rows = list(rows)
    if not rows:
        rows = [dict(ok=False, error="no cases declared or measured")]
    return dict(status="PASS" if all(r["ok"] for r in rows) else "FAIL", rows=rows)


def _cell(value):
    if isinstance(value, dict):
        return "<br>".join(f"{k}={_cell(v)}" for k, v in value.items())
    if isinstance(value, list):
        return ", ".join(map(_cell, value))
    if isinstance(value, str) and value.endswith((".jsonl", ".png", ".json")) and "/" in value:
        return f"[{Path(value).name}]({value})"
    return str(value if value is not None else "—").replace("|", "&#124;").replace("\n", " ")


def _publish(out, report):
    checks = report["checks"]
    lines = [f"# {report['task']} 入库报告", "", f"**{report['status']}** · [完整数值、路径和任务包摘要](report.json)", ""]
    lines += [f"- {v['status']}　{CHECKS[k]}" for k, v in checks.items()]
    for key, result in checks.items():
        lines += ["", f"## {CHECKS[key]} · {result['status']}", ""]
        rows = result["rows"]
        keys = list(dict.fromkeys(k for r in rows for k in r))
        lines.extend(["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)])
        lines += ["| " + " | ".join(_cell(row.get(k)) for k in keys) + " |" for row in rows]
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def admit(args):
    out = args.out_dir
    check(args.workers > 0, "--workers must be positive")
    check(not out.exists() or not any(out.iterdir()), "select a fresh admission output directory")
    out.mkdir(parents=True, exist_ok=True)
    checks = {}

    def measure(key, action):
        try:
            checks[key] = _result(action())
        except Exception as exc:
            checks[key] = _result([dict(ok=False, error=f"{type(exc).__name__}: {exc}")])

    measure("basis", lambda: concordance(_yaml(args.task / "task.yaml")))
    try:
        ctx = Context(args)
    except Exception as exc:
        for key in CHECKS.keys() - checks.keys():
            checks[key] = _result([dict(ok=False, error=f"task package: {exc}")])
    else:
        cases = [(ctx.reference, s) for s in ctx.states] + [(None, ctx.states[0])]
        try:
            cases.extend(pairs.cases(ctx))
        except (KeyError, TypeError, ValueError):
            pass  # The pair/probe checks report their own declaration errors.
        ctx.prepare(cases, args.workers)
        for key, fn in (("pairs", pairs.check), ("input", input.check), ("reset", reset.check),
                        ("replay", replay.check), ("physics", physics.check), ("noop", gates.noop),
                        ("reference", gates.reference), ("anti_cheat", pairs.probes)):
            measure(key, lambda: fn(ctx))
    status = "PASS" if all(v["status"] == "PASS" for v in checks.values()) else "FAIL"
    files = {p.relative_to(args.task).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(args.task.rglob("*")) if p.is_file() and "__pycache__" not in p.parts
             and not p.resolve().is_relative_to(out.resolve())}
    _publish(out, dict(task=args.task.name, task_files_sha256=files, status=status,
                       checks={k: checks[k] for k in CHECKS}))
    return dict(status=status, markdown=str(out / "report.md"), json=str(out / "report.json"))
