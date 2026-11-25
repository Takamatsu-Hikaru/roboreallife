#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
tasks=(parcel_induct_v0 parcel_lookalike_v0 parcel_faceup_v0 parcel_jam_v0)
stage=${1:?before or panorama}
review=out/review/parcel/$stage
mkdir -p "$review"
exec > >(tee "$review/build-verify.log") 2>&1

for task in "${tasks[@]}"; do
    grep 'hash: "' "tasks/$task/task.yaml" > "$review/$task.hashes"
done
python assets/build/parcel.py
python -m scenes.parcel_induct_v0.build
for task in "${tasks[@]}"; do
    echo "=== $task ==="
    python -m tools.freeze_initial_states "tasks/$task"
    grep 'hash: "' "tasks/$task/task.yaml" | diff - "$review/$task.hashes"
    python -m tools.verify_states "tasks/$task"
    python -m tools.panorama "tasks/$task" -o "$review/$task"
done
python -m rrl.assets.check assets/parcel
