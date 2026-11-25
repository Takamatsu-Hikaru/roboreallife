"""Which success conditions did no wrong solution or anti-cheat probe ever fail in an admission run?

    python -m tools.admit_coverage <runs/<task>_<tag>_admit> [more admit dirs ...]

A condition that nothing ever fails has no regression protection: the admission would still pass if
the condition were deleted or broken. Exit status 1 if any condition of success.all is uncovered.
"""

import json
import sys
from pathlib import Path

import yaml


IGNORED = {"reference", "noop"}      # the idle subject fails nearly everything: it covers nothing


def coverage(admit_dir):
    report = json.loads((Path(admit_dir) / "report.json").read_text(encoding="utf-8"))
    # The report names the task by the path it was admitted from (often a wiped workspace): look the
    # task up by name in this checkout.
    task_yaml = Path("tasks") / Path(report["task"]).name / "task.yaml"
    task = yaml.safe_load(task_yaml.read_text(encoding="utf-8"))
    failed = {}
    for section in ("pairs", "anti_cheat"):
        for row in report["checks"].get(section, {}).get("rows", []):
            if row.get("subject") in IGNORED or "metric" in row:        # variants are legal
                continue
            for name in row.get("unmet") or []:
                failed.setdefault(name, set()).add(row["subject"])
    return task["success"]["all"], failed


def main():
    uncovered_any = False
    for admit_dir in sys.argv[1:]:
        required, failed = coverage(admit_dir)
        uncovered = [c for c in required if c not in failed]
        uncovered_any |= bool(uncovered)
        print(f"== {admit_dir}")
        for c in required:
            print(f"   {c:<22} {', '.join(sorted(failed.get(c, ()))) or 'NEVER FAILED'}")
        print(f"   uncovered: {uncovered or 'none'}")
    sys.exit(1 if uncovered_any else 0)


if __name__ == "__main__":
    main()
