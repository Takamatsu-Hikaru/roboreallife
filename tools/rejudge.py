"""Re-score every trace of a run directory with the current judge and task package (no simulation).

    python -m tools.rejudge /data/rrl/roboreallife/runs/store_v3
Prints the stored online verdict next to the fresh offline verdict for each episode.
"""

import glob
import json
import sys
from pathlib import Path

from rrl.judge import judge
from rrl.task import load_task
from rrl.trace import read_trace

root = Path(sys.argv[1])
wins = 0
paths = sorted(glob.glob(str(root / "**" / "trace.jsonl"), recursive=True))
for path in paths:
    trace = read_trace(path)
    task = load_task(Path("tasks") / trace.header["task_id"], verify_basis=False)
    fresh = judge(task, trace)
    online = Path(path).with_name("online-verdict.json")
    before = json.loads(online.read_text(encoding="utf-8"))["success"] if online.exists() else None
    failed = [k for k in task.required if not fresh["conditions"][k].get("at_end")]
    wins += bool(fresh["success"])
    print(f"{trace.header['init_state']}: online={before} offline={fresh['success']} "
          f"{fresh.get('success_time') if fresh['success'] else failed}")
print(f"{wins}/{len(paths)} succeed under judge {fresh['judge_version'] if paths else '-'}")
