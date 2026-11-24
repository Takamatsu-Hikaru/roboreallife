#!/usr/bin/env bash
# Build the warehouse assets and scene, freeze and verify the initial states, probe the totes under
# the scene's contact settings, then run one solution set into runs/warehouse_<tag>_<solution>.
# Run from the synced repo on a Moore node:
#
#   bash tools/warehouse_suite.sh v1 reference [state ...]   # reference on all (or the given) states
#   bash tools/warehouse_suite.sh v1 wrong                   # wrong solutions, 2 states each
#   bash tools/warehouse_suite.sh v1 none                    # build, freeze, verify and probe only
set -euo pipefail
tag=$1; solution=$2; shift 2
R=/data/rrl/roboreallife/runs
task=tasks/warehouse_tote_v0
python assets/build/warehouse.py
python -m scenes.warehouse_v0.build
python -m tools.freeze_initial_states "$task"
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
python -m rrl.assets.physics assets/warehouse --only tote_a tote_c --scene scenes/warehouse_v0/scene.xml 2>&1 | grep -E 'PASS|FAIL' | cut -c1-110 || true
out="$R/warehouse_${tag}_${solution}"
case "$solution" in
  none) ;;
  wrong)
    rm -rf "$out"
    python -m tools.wrong_check "$task" --states amr_01 amr_02 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true ;;
  *)
    rm -rf "$out"
    states=all
    if [ $# -gt 0 ]; then states=$(IFS=,; echo "$*"); fi
    python -m rrl run-batch --task "$task" --subject "$solution" --init-states "$states" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -12 ;;
esac
echo FINISHED
