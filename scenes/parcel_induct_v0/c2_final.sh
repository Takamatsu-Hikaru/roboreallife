#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
tasks=(parcel_induct_v0 parcel_lookalike_v0 parcel_faceup_v0 parcel_jam_v0)
review=out/review/parcel
baseline=../repo-codex-pc-before-20261125/$review/before/physics-before.json

case "${1:?quality, reference, or both}" in
    both)
        tag=${2:?reference run tag}
        ref_workspace="$(mktemp -d "${PWD}-refs-XXXXXX")"
        cp -a . "$ref_workspace"
        (cd "$ref_workspace" && bash scenes/parcel_induct_v0/c2_final.sh reference "$tag") &
        reference_pid=$!
        quality_status=0
        bash scenes/parcel_induct_v0/c2_final.sh quality || quality_status=$?
        reference_status=0
        wait "$reference_pid" || reference_status=$?
        cp -a "$ref_workspace/$review/reference" "$review/"
        test "$quality_status" -eq 0 && test "$reference_status" -eq 0
        ;;
    quality)
        bash scenes/parcel_induct_v0/c2_review.sh panorama
        python -m scenes.parcel_induct_v0.c2_head
        python -m scenes.parcel_induct_v0.audit compare "$baseline" | tee "$review/physics-audit.log"
        for task in "${tasks[@]}"; do
            cameras=(overview head)
            if [[ "$task" == parcel_induct_v0 ]]; then cameras+=(review_factory); fi
            python -m tools.quality_shot "tasks/$task" --camera "${cameras[@]}" --spp 256 \
                -o "$review/quality/$task"
        done | tee "$review/quality.log"
        ;;
    reference)
        tag=${2:?reference run tag}
        mkdir -p "$review/reference"
        for task in "${tasks[@]}"; do
            grep 'hash: "' "tasks/$task/task.yaml" > "$review/reference/$task.hashes"
        done
        for task in "${tasks[@]}"; do
            echo "=== $task ==="
            log="$review/reference/$task.log"
            TASK="$task" bash tools/parcel_suite.sh "$tag" reference | tee "$log"
            grep 'hash: "' "tasks/$task/task.yaml" | diff - "$review/reference/$task.hashes"
            grep -q '^ALL STATES REPRODUCE$' "$log"
            test "$(grep -c '^table_[0-9][0-9] .* OK .*success' "$log")" -eq 10
            grep -q '^10/10 finished$' "$log"
        done
        for task in "${tasks[@]}"; do
            python -m tools.freeze_initial_states "tasks/$task"
            grep 'hash: "' "tasks/$task/task.yaml" | diff - "$review/reference/$task.hashes"
        done
        python -m scenes.parcel_induct_v0.audit compare "$baseline" > "$review/reference/physics-audit.log"
        python -m scenes.parcel_induct_v0.audit paths "$tag" | tee "$review/reference/paths.log"
        ;;
    *) exit 2 ;;
esac
