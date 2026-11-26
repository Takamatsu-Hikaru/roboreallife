#!/usr/bin/env bash
# Build the household assets, kitchen fixtures and task packages, freeze and verify the initial states,
# probe the assets under the scene's contact settings, then run one solution set into
# runs/<task>_<tag>_<solution>. Run from the synced repo on a Moore node:
#
#   TASK=home_tea_return_v0 bash tools/home_suite.sh h1 reference   # reference on all states
#   TASK=home_tea_return_v0 bash tools/home_suite.sh h1 wrong       # wrong solutions, 2 states each
#   TASK=home_tea_return_v0 bash tools/home_suite.sh h1 admit       # full admission
#   TASK=home_tea_return_v0 bash tools/home_suite.sh h1 none        # build, freeze, verify and probe only
# Design: lead/tasks/H1-household-spec.md.
set -euo pipefail
tag=$1; solution=$2
R=/data/rrl/roboreallife/runs
name=${TASK:-home_box_mat_v0}
task=tasks/$name
python assets/build/home.py >/dev/null
python -m scenes.home_kitchen_v1.build >/dev/null
python -m scenes.home_kitchen_v1.tasks
python -m tools.freeze_initial_states "$task"
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
scene=scenes/home_kitchen_v1/scene_tea.xml
[ "$name" = home_box_mat_v0 ] && scene=scenes/home_kitchen_v1/scene_cup.xml
python -m rrl.assets.physics assets/home --scene "$scene" 2>&1 | grep -E 'PASS|FAIL' | cut -c1-110 || true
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
    python -m tools.wrong_check "$task" --states home_01 home_02 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true ;;
  *)
    rm -rf "$out"
    python -m rrl run-batch --task "$task" --subject "$solution" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -21 ;;
esac
echo "FINISHED $name"
