"""Progress of a (possibly unfinished) batch: finished episodes, their verdicts, images so far.

    python -m tools.run_peek /data/rrl/roboreallife/runs/store_v1_ref1
"""

import json
import sys
from pathlib import Path


def main():
    run = Path(sys.argv[1])
    episodes = sorted(p for p in (run / "traces").iterdir() if p.is_dir()) if (run / "traces").exists() else []
    done = 0
    for ep in episodes:
        images = len(list((ep / "images").glob("*.png"))) if (ep / "images").exists() else 0
        verdict = ep / "online-verdict.json"
        if verdict.exists():
            done += 1
            v = json.loads(verdict.read_text())
            timing = json.loads((ep / "timing.json").read_text()) if (ep / "timing.json").exists() else {}
            failing = sorted(k for k, c in v["conditions"].items() if not c["at_end"])
            print(f"{ep.name.split('__')[3]:10s} {'OK  ' if v['success'] else 'FAIL'} {v['reason']:14s} "
                  f"t={v.get('success_time')} wall={timing.get('wall_s', 0):.0f}s render={timing.get('render_s', 0):.0f}s "
                  f"false_at_end={failing}")
        else:
            print(f"{ep.name.split('__')[3]:10s} running, {images} images so far")
    print(f"{done}/{len(episodes)} finished")


if __name__ == "__main__":
    main()
