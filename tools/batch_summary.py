"""One line per episode from a run-batch directory: verdict and the success conditions false at the end.

    python -m tools.batch_summary out/runs/store_ref_c
"""

import glob
import json
import sys
from pathlib import Path

from rrl.task import load_task

root = Path(sys.argv[1])
rows = sorted(glob.glob(str(root / "**" / "online-verdict.json"), recursive=True))
wins = 0
for path in rows:
    v = json.loads(Path(path).read_text(encoding="utf-8"))
    name = Path(path).parent.name
    task = load_task(Path("tasks") / name.split("__")[0], verify_basis=False)
    failed = [k for k in task.required if not v["conditions"][k].get("at_end")]
    wins += bool(v["success"])
    print(name.split("__")[3], "SUCCESS" if v["success"] else "FAIL", v.get("success_time") if v["success"] else failed)
print(f"{wins}/{len(rows)} succeeded")
