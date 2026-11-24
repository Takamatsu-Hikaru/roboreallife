"""Run and audit the pharmacy gate through the published batch and trace interfaces."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from statistics import median, quantiles

from rrl.judge import judge
from tasks.pharmacy_pick_v0.witnesses import behavior
from rrl.task import load_task
from rrl.trace import read_trace

TASK = Path("tasks/pharmacy_pick_v0")
WRONG = ("noop", "wrong_item", "not_released", "drop_outside", "on_rim", "sweep_neighbor", "declare_early")
WRONG_STATES = ("shelf_01", "shelf_02", "shelf_03")


def require(predicate, message):
    if not predicate:
        raise ValueError(message)


def run_gates(root, workers):
    root.mkdir(parents=True, exist_ok=True)
    for name in ("reference", *WRONG):
        states = "all" if name == "reference" else ",".join(WRONG_STATES)
        cmd = [sys.executable, "-m", "rrl", "run-batch", "--task", str(TASK), "--subject", name,
               "--init-states", states, "--workers", str(workers), "--repeats", "1", "-o", str(root / name)]
        subprocess.run(cmd, check=True)
    with (root / "pytest.log").open("w", encoding="utf-8") as log:
        subprocess.run([sys.executable, "-m", "pytest", "-q"], stdout=log, stderr=subprocess.STDOUT, check=True)


def write_timings(path, rows):
    lines = ["# 参考解逐局耗时", "",
             "动作和确认两列使用仿真秒。其余列使用墙钟秒，占比的分母为该局墙钟。",
             "", "| 初态 | 动作 | 确认 | 墙钟 | 判分 | 判分占比 | 渲染 | 渲染占比 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        t = r["timing"]
        wall, score, rgb = t["wall_s"], t["judge_s"], t["render_s"]
        lines.append(f'| [{r["state"]}]({r["trace"]}) | {r["action_s"]:.2f} | {r["elapsed_s"]:.2f} | '
                     f'{wall:.3f} | {score:.3f} | {100*score/wall:.2f}% | {rgb:.3f} | {100*rgb/wall:.2f}% |')
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def verify(root):
    task = load_task(TASK)
    failures = {row["path"].split("#")[-1]: set(row["expected_failures"]) for row in task.wrong_solutions}
    require(set(failures) == set(WRONG), "wrong solution registry incomplete")
    results = []
    for name in ("reference", *WRONG):
        directory = root / name
        report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
        require((directory / "report.md").stat().st_size > 0, "missing markdown report")
        ids = list(report["episodes"].values())
        states = set(task.init_states if name == "reference" else WRONG_STATES)
        require({i["init_state"] for i in ids} == states and len(ids) == len(states), f"{name}: incomplete cohort")
        for row in ids:
            path = directory / row["trace_path"]
            tr = read_trace(path)
            offline = judge(task, tr)
            live = json.loads(path.with_name("online-verdict.json").read_text(encoding="utf-8"))
            require(offline == live, f"{path}: offline/online fields differ")
            require(tr.header["init_state_hash"] == task.init_states[row["init_state"]], f"{path}: reset mismatch")
            require(tr.header["subject"] == {"name": name, "type": "scripted", "privileged": True}, "wrong subject")
            require(offline["valid"] and offline["success"] == (name == "reference"), f"{path}: {tr.end}")
            require(tr.end["reason"] == row["reason"] == live["reason"], f"{path}: stop mismatch")
            require(row["valid"] and row["success"] == live["success"], f"{path}: report mismatch")
            require(all(d["subject_done"] or d["feedback"]["ok"] for d in tr.decisions), f"{path}: rejected action")
            if name != "noop":
                require(tr.header["control_mode"] == "ee_position", "wrong control mode")
            missing = sorted(k for k in task.required if not live["conditions"][k]["at_end"])
            if name in failures:
                require(failures[name] <= set(missing), f"{path}: expected {failures[name]}, got {missing}")
            try:
                evidence = behavior(name, task, tr, live)
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from exc
            timing = json.loads(path.with_name("timing.json").read_text(encoding="utf-8"))
            results.append(dict(subject=name, state=row["init_state"], trace=path.relative_to(root).as_posix(),
                                reason=live["reason"], missing=missing, stage=live["stage_reached"],
                                action_s=row["action_s"], elapsed_s=row["sim_elapsed_s"], timing=timing, **evidence))
    summaries = [line for line in (root / "pytest.log").read_text(encoding="utf-8").splitlines()
                 if re.fullmatch(r"\d+ passed(?:, \d+ warnings?)? in [\d.]+s(?: \([\d:]+\))?", line)]
    require(len(summaries) == 1 and int(summaries[0].split()[0]) >= 182, "incomplete regression suite")
    tests = summaries[0]
    references = [r for r in results if r["subject"] == "reference"]
    write_timings(root / "timings.md", references)
    action = [r["action_s"] for r in references]
    p90 = quantiles(action, n=10, method="inclusive")[8]
    evidence = {"episodes": results, "action_s": {"median": median(action), "p90": p90, "max": max(action)},
                "budget_candidates_s": {str(m): p90*m for m in (1.2, 1.5, 2)}, "pytest": tests}
    (root / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    lines = ["PASS  run-batch produced Markdown and JSON reports for 8 subjects",
             "PASS  noop exhausted its decision budget at stage 0 on 3/3 starts",
             f"PASS  reference succeeded on {len(action)}/20 frozen starts via ee_position",
             "PASS  7 wrong subjects failed for their specified reasons on 3/3 starts each",
             f"PASS  offline judge matched every online verdict field in {len(results)}/{len(results)} episodes",
             f"PASS  {tests}"]
    summary = "\n".join(lines) + "\n"
    (root / "gates.txt").write_text(summary, encoding="utf-8")
    print(summary, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--verify-only", action="store_true", help="audit an existing full run")
    args = parser.parse_args()
    if not args.verify_only:
        run_gates(args.out, args.workers)
    verify(args.out)
