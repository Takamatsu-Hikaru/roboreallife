#!/usr/bin/env bash
# Build the store-front assets, scene and task packages, freeze and verify the initial states, probe the
# assets under the scene's contact settings, then run one solution set into runs/<task>_<tag>_<solution>.
# Run from the synced repo on a Moore node:
#
#   bash tools/store_front_suite.sh f1 reference     # reference solution on all states
#   bash tools/store_front_suite.sh f1 wrong         # wrong solutions, 2 states each
#   bash tools/store_front_suite.sh f1 admit         # full admission (reference, wrong, variants, probes)
#   bash tools/store_front_suite.sh f1 none          # build, freeze, verify and probe only
# TASK=store_front_hot_v1 bash tools/store_front_suite.sh ...   # another counter task (default: L1 bag)
set -euo pipefail
tag=$1; solution=$2
R=/data/rrl/roboreallife/runs
name=${TASK:-store_front_bag_v1}
task=tasks/$name
python assets/build/store_front.py >/dev/null
python -m scenes.store_front_v1.build >/dev/null
if [ -f scenes/store_front_v1/tasks.py ]; then python -m scenes.store_front_v1.tasks; fi
python -m tools.freeze_initial_states "$task"
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
python -m rrl.assets.physics assets/store_front --scene scenes/store_front_v1/scene.xml 2>&1 | grep -E 'PASS|FAIL' | cut -c1-110 || true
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
    python -m tools.wrong_check "$task" --states counter_01 counter_02 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true ;;
  *)
    rm -rf "$out"
    python -m rrl run-batch --task "$task" --subject "$solution" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -21 ;;
esac
echo "FINISHED $name"
