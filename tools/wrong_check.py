"""Run every wrong solution of a task on a few initial states and check it fails for the declared reasons.

A wrong solution passes this check when the episode is judged a failure AND every condition listed in
its expected_failures is false at the end. Extra failing conditions are reported, not rejected.

    python -m tools.wrong_check tasks/bolt_sort_v0 --states tray_01 tray_05 -o out/runs/bolt_wrong [--only laid_down]
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from rrl.task import load_task


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--states", nargs="+", required=True)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument("--only", nargs="*", help="solution names to run (default: all wrong solutions)")
    args = parser.parse_args()
    task = load_task(args.task, verify_basis=False)
    ok_all = True
    for row in task.wrong_solutions:
        path, expected = row["path"], set(row["expected_failures"])
        if args.only and path.split("#")[-1] not in args.only:
            continue
        for state in args.states:
            out = args.out / path.split("#")[-1]
            result = subprocess.run([sys.executable, "-m", "rrl", "run", "--task", str(args.task), "--subject", path,
                                     "--init-state", state, "--repeat", "0", "-o", str(out)],
                                    capture_output=True, text=True)
            try:
                verdict = json.loads(result.stdout)["verdict"]
            except (ValueError, KeyError):
                print(f"{path:32s} {state}: RUN ERROR {result.stderr.strip().splitlines()[-1:]}")
                ok_all = False
                continue
            false_at_end = {k for k in task.required if not verdict["conditions"][k].get("at_end")}
            good = not verdict["success"] and expected <= false_at_end
            ok_all &= good
            extra = sorted(false_at_end - expected)
            print(f"{path:32s} {state}: {'OK ' if good else 'BAD'} success={verdict['success']} "
                  f"missing_expected={sorted(expected - false_at_end)} extra={extra}")
    print("ALL OK" if ok_all else "SOME WRONG SOLUTIONS NOT CAUGHT AS DECLARED")


if __name__ == "__main__":
    main()
