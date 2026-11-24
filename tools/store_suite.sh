#!/usr/bin/env bash
# Build the store v1 scene family, (re)write and freeze the task packages, then run the given
# solution on the given tasks into runs/<task>_<tag>. Run from the synced repo on a Moore node:
#
#   bash tools/store_suite.sh <tag> <solution> <task> [<task> ...]
#   bash tools/store_suite.sh ref10 reference store_restock_v1 store_lookalike_v1
#   bash tools/store_suite.sh wrong1 wrong store_restock_v1        # wrong solutions, 2 states each
set -euo pipefail
tag=$1; solution=$2; shift 2
R=/data/rrl/roboreallife/runs
python assets/build/drinks_lod.py >/dev/null
python assets/build/cooler.py >/dev/null
python -m scenes.store_cooler_v1.build
python -m scenes.store_cooler_v1.tasks
for task in "$@"; do
  python -m tools.freeze_initial_states "tasks/$task" >/dev/null 2>&1
  out="$R/${task}_${tag}"
  rm -rf "$out"
  echo "== $task ($solution) -> $out"
  if [ "$solution" = wrong ]; then
    python -m tools.wrong_check "tasks/$task" --states shelf_01 shelf_04 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true
  else
    python -m rrl run-batch --task "tasks/$task" --subject "$solution" --workers 10 -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -11
  fi
done
