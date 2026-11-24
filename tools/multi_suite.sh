#!/usr/bin/env bash
# Run one suite mode for several tasks in sequence (each through its scene's suite script).
#   bash tools/multi_suite.sh warehouse v8 reference warehouse_tote_v0 warehouse_queue_v0
set -uo pipefail
family=$1; tag=$2; mode=$3; shift 3
for t in "$@"; do
  TASK=$t bash "tools/${family}_suite.sh" "$tag" "$mode" || echo "SUITE FAILED $t"
done
echo "ALL SUITES DONE"
