#!/usr/bin/env bash
# Build the pharmacy scene variants and task packages, freeze and verify the initial states, probe the
# medicine boxes under the scene's contact settings, then run one solution set into
# runs/<task>_<tag>_<solution>. Run from the synced repo on a Moore node:
#
#   bash tools/pharmacy_suite.sh v3 reference     # reference solution on all states
#   bash tools/pharmacy_suite.sh v3 wrong         # wrong solutions, 2 states each
#   bash tools/pharmacy_suite.sh v3 admit         # full admission (reference, wrong, variants, probes)
#   bash tools/pharmacy_suite.sh v3 none          # build, freeze, verify and probe only
# TASK=pharmacy_order_v0 bash tools/pharmacy_suite.sh ...   # another pharmacy task (default: L1)
# WORKERS=24 ... admit                                      # admission episodes run in parallel (default 8)
set -euo pipefail
tag=$1; solution=$2
R=/data/rrl/roboreallife/runs
name=${TASK:-pharmacy_pick_v0}
task=tasks/$name
python -m scenes.pharmacy_v0.build
python -m scenes.pharmacy_v0.tasks
python -m tools.freeze_initial_states "$task"
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
python -m rrl.assets.physics assets/pharmacy --scene scenes/pharmacy_v0/scene.xml 2>&1 | grep -E 'PASS|FAIL' | cut -c1-110 || true
out="$R/${name}_${tag}_${solution}"
case "$solution" in
  none) ;;
  admit)
    rm -rf "$out"
    export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
    python -m rrl admit --task "$task" -o "$out" --workers "${WORKERS:-8}" >"$out.admit.log" 2>&1 && echo "ADMIT EXIT 0" || echo "ADMIT EXIT $?"
    grep -E '^- (PASS|FAIL)' "$out/report.md" || tail -20 "$out.admit.log" ;;
  wrong)
    rm -rf "$out"
    python -m tools.wrong_check "$task" --states shelf_01 shelf_02 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true ;;
  *)
    rm -rf "$out"
    python -m rrl run-batch --task "$task" --subject "$solution" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -21 ;;
esac
echo "FINISHED $name"
