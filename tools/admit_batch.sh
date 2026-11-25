#!/usr/bin/env bash
# Re-admit a list of tasks one after another, each through its scene's suite script, and print one
# summary line per task. Run from the synced repo on a Moore node:
#   bash tools/admit_batch.sh <tag> warehouse_tote_v0 pharmacy_pick_v0 ...
set -uo pipefail
tag=$1; shift
for t in "$@"; do
  case "$t" in
    warehouse_*) suite=warehouse ;;
    pharmacy_*) suite=pharmacy ;;
    store_front_*) suite=store_front ;;
    bolt_*) suite=bolt ;;
    parcel_*) suite=parcel ;;
    *) echo "BATCH $t: no suite"; continue ;;
  esac
  log=$(TASK=$t bash "tools/${suite}_suite.sh" "$tag" admit 2>&1)
  status=$(grep -o 'ADMIT EXIT [0-9]*' <<<"$log" | tail -1)
  fails=$(grep -E '^- FAIL' <<<"$log" | tr '\n' ' ')
  echo "BATCH $t ${status:-NO ADMIT LINE} $fails"
done
echo "BATCH DONE"
