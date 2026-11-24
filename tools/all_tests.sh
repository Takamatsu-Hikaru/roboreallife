#!/usr/bin/env bash
# Build every generated scene the tests read, freeze their initial states, then run pytest.
# Run from the synced repo on a Moore node: bash tools/all_tests.sh
set -uo pipefail
python -m scenes.pharmacy_v0.build && python -m tools.freeze_initial_states tasks/pharmacy_pick_v0 >/dev/null
python assets/build/warehouse.py >/dev/null && python -m scenes.warehouse_v0.build \
  && python -m tools.freeze_initial_states tasks/warehouse_tote_v0 >/dev/null
bash tools/store_suite.sh none none >/dev/null 2>&1
for t in store_restock_v1 store_lookalike_v1 store_empty_lane_v1 store_fill_lane_v1 store_misplaced_v1; do
  python -m tools.freeze_initial_states "tasks/$t" >/dev/null 2>&1
done
python -m pytest -q -p no:cacheprovider 2>&1 | grep -E 'passed|failed|error|FAILED' | tail -15
echo TESTS DONE
