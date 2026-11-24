#!/usr/bin/env bash
# Build the warehouse assets, scene variants and task packages, freeze and verify the initial states,
# probe the totes under the scene's contact settings, then run one solution set into
# runs/<task>_<tag>_<solution>. Run from the synced repo on a Moore node:
#
#   bash tools/warehouse_suite.sh v1 reference [state ...]   # reference on all (or the given) states
#   bash tools/warehouse_suite.sh v1 wrong                   # wrong solutions, 2 states each
#   bash tools/warehouse_suite.sh v1 admit                   # full admission (python -m rrl admit)
#   bash tools/warehouse_suite.sh v1 none                    # build, freeze, verify and probe only
# TASK=warehouse_queue_v0 bash tools/warehouse_suite.sh ...  # another warehouse task (default: L1)
set -euo pipefail
tag=$1; solution=$2; shift 2
R=/data/rrl/roboreallife/runs
name=${TASK:-warehouse_tote_v0}
task=tasks/$name
python assets/build/warehouse.py
python -m scenes.warehouse_v0.build
python -m scenes.warehouse_v0.tasks
python -m tools.freeze_initial_states "$task"
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
python -m rrl.assets.physics assets/warehouse --only tote_a tote_c --scene scenes/warehouse_v0/scene.xml 2>&1 | grep -E 'PASS|FAIL' | cut -c1-110 || true
out="$R/${name}_${tag}_${solution}"
case "$solution" in
  none) ;;
  admit)
    rm -rf "$out"
    export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
    python -m rrl admit --task "$task" -o "$out" --workers 8 >"$out.admit.log" 2>&1 && echo "ADMIT EXIT 0" || echo "ADMIT EXIT $?"
    grep -E '^- (PASS|FAIL)' "$out/report.md" || tail -20 "$out.admit.log" ;;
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
echo "FINISHED $name"
