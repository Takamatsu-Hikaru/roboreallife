#!/usr/bin/env bash
# Build the parcel-station assets and the four scene variants, freeze and verify a task's initial states,
# then run one solution set into runs/<task>_<tag>_<solution>. Run from the synced repo on a Moore node:
#
#   TASK=parcel_jam_v0 bash tools/parcel_suite.sh j1 reference   # reference solution on all states
#   TASK=parcel_jam_v0 bash tools/parcel_suite.sh j1 wrong       # wrong solutions, 2 states each
#   TASK=parcel_jam_v0 bash tools/parcel_suite.sh j1 admit       # full admission
#   TASK=parcel_jam_v0 bash tools/parcel_suite.sh j1 path        # kinematic dry run of the reference (2 states)
#   TASK=parcel_jam_v0 bash tools/parcel_suite.sh j1 none        # build, freeze and verify only
#   TASK=... bash tools/parcel_suite.sh j1 probe:<name>          # one declared subject on every state
# Default TASK: parcel_induct_v0 (L1).
set -euo pipefail
tag=$1; solution=$2
R=/data/rrl/roboreallife/runs
name=${TASK:-parcel_induct_v0}
task=tasks/$name
python assets/build/parcel.py >/dev/null
python -m scenes.parcel_induct_v0.build >/dev/null
python -m scenes.parcel_induct_v0.tasks
python -m tools.freeze_initial_states "$task"
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
out="$R/${name}_${tag}_${solution//:/_}"
case "$solution" in
  none) ;;
  path)
    for s in table_01 table_02; do python -m tools.path_check "$task" --init "$s" 2>&1 | grep -vE '^ *ok' | tail -25 || true; done ;;
  admit)
    rm -rf "$out"
    export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
    python -m rrl admit --task "$task" -o "$out" --workers 10 >"$out.admit.log" 2>&1 && echo "ADMIT EXIT 0" || echo "ADMIT EXIT $?"
    grep -E '^- (PASS|FAIL)' "$out/report.md" || tail -20 "$out.admit.log" ;;
  wrong)
    rm -rf "$out"
    python -m tools.wrong_check "$task" --states table_01 table_02 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true ;;
  probe:*)
    rm -rf "$out"
    python -m rrl run-batch --task "$task" --subject "solutions.yaml#${solution#probe:}" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -21 ;;
  *)
    rm -rf "$out"
    python -m rrl run-batch --task "$task" --subject "$solution" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -21 ;;
esac
echo "FINISHED $name"
