#!/usr/bin/env bash
# Build every generated scene the tests read, freeze their initial states, then run pytest.
# Run from the synced repo on a Moore node: bash tools/all_tests.sh
# The exit status is pytest's (or the first failing build step's), not the last echo's.
set -uo pipefail
step() { "$@" || { echo "BUILD STEP FAILED: $*"; exit 2; }; }
# Reproducibility: everything below regenerates files that are committed. Snapshot them first and
# fail if a rebuild changes any (generators, scene builds and frozen hashes must match the commit).
snap=$(mktemp -d)
cp -r scenes tasks assets "$snap/"
step python scenes/pharmacy_v0/gen/write_ph_tasks.py
step python scenes/pharmacy_v0/gen/write_ph_probes.py
step python scenes/warehouse_v0/gen/write_wh_tasks.py
step python -m scenes.pharmacy_v0.build
step python -m scenes.pharmacy_v0.tasks
for t in tasks/pharmacy_*_v0; do step python -m tools.freeze_initial_states "$t"; done
step python assets/build/warehouse.py
step python -m scenes.warehouse_v0.build
step python -m scenes.warehouse_v0.tasks
for t in tasks/warehouse_*_v0; do step python -m tools.freeze_initial_states "$t"; done
step python assets/build/store_front.py
step python -m scenes.store_front_v1.build
step python -m scenes.store_front_v1.tasks
for t in tasks/store_front_*_v1; do step python -m tools.freeze_initial_states "$t"; done
step python assets/build/bolts.py
step python -m scenes.bolt_sort_v0.build
step python -m scenes.bolt_sort_v0.tasks
for t in tasks/bolt_*_v0; do step python -m tools.freeze_initial_states "$t"; done
step python assets/build/parcel.py
step python -m scenes.parcel_induct_v0.build
step python -m scenes.parcel_induct_v0.tasks
for t in tasks/parcel_*_v0; do step python -m tools.freeze_initial_states "$t"; done
step python assets/build/home.py
step python -m scenes.home_kitchen_v1.build
step python -m scenes.home_kitchen_v1.tasks
for t in home_box_mat_v0 home_tea_return_v0 home_tea_all_v0 home_tea_misplaced_v0; do
  step python -m tools.freeze_initial_states "tasks/$t"
done
bash tools/store_suite.sh none none >/dev/null 2>&1 || { echo "BUILD STEP FAILED: store_suite"; exit 2; }
for t in store_restock_v1 store_lookalike_v1 store_empty_lane_v1 store_fill_lane_v1 store_misplaced_v1; do
  step python -m tools.freeze_initial_states "tasks/$t"
done
drift=$(for d in scenes tasks assets; do diff -rq "$snap/$d" "$d"; done 2>&1 | grep -v __pycache__ || true)
rm -rf "$snap"
if [ -n "$drift" ]; then
  echo "REBUILD CHANGED COMMITTED FILES:"; echo "$drift" | head -40
  echo "TESTS DONE (rebuild drift)"; exit 3
fi
echo "rebuild reproduces the committed files"
python -m pytest -q -p no:cacheprovider > /tmp/rrl_pytest.log 2>&1
status=$?
grep -E 'passed|failed|error|FAILED' /tmp/rrl_pytest.log | tail -15
echo "TESTS DONE (pytest exit $status)"
exit $status
