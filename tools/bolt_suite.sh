#!/usr/bin/env bash
# Build the bolt-sorting assets, scene variants and task packages, freeze and verify the initial states,
# then run one solution set into runs/<task>_<tag>_<solution>. Run from the synced repo on a Moore node:
#
#   bash tools/bolt_suite.sh b1 reference      # reference solution on all states
#   bash tools/bolt_suite.sh b1 wrong          # wrong solutions, 2 states each
#   bash tools/bolt_suite.sh b1 admit          # full admission (reference, wrong, variants, probes)
#   bash tools/bolt_suite.sh b1 path           # kinematic dry run (tools/path_check) of SUBJECTS on STATES
#   bash tools/bolt_suite.sh b1 none           # build, freeze, verify and probe only
#   bash tools/bolt_suite.sh b1 <solution>     # any solutions.yaml entry, on all states
# TASK=bolt_length_v0 bash tools/bolt_suite.sh ...   # another bolt task (default: L1 bolt_sort_v0)
# The L1 package keeps its committed state hashes: it is verified, never re-frozen, and the base scene and
# the L1 assets must come out of the builders byte-identical.
set -euo pipefail
tag=$1; solution=$2
R=/data/rrl/roboreallife/runs
name=${TASK:-bolt_sort_v0}
task=tasks/$name
before=$(mktemp -d)
cp scenes/bolt_sort_v0/scene.xml scenes/bolt_sort_v0/layout.yaml "$before/"
for a in bolt_m16 bolt_m20 bolt_m24 bin_m16 bin_m20 bin_m24 workbench part_tray; do
  mkdir -p "$before/$a"; cp assets/bolts/$a/*.obj assets/bolts/$a/model.xml "$before/$a/"
done
python assets/build/bolts.py >/dev/null
python -m scenes.bolt_sort_v0.build >/dev/null
python -m scenes.bolt_sort_v0.tasks
changed=0
for f in scene.xml layout.yaml; do cmp -s "$before/$f" scenes/bolt_sort_v0/$f || { echo "BASE SCENE CHANGED: $f"; changed=1; }; done
for a in bolt_m16 bolt_m20 bolt_m24 bin_m16 bin_m20 bin_m24 workbench part_tray; do
  for f in "$before/$a"/*; do cmp -s "$f" "assets/bolts/$a/$(basename "$f")" || { echo "L1 ASSET CHANGED: $a/$(basename "$f")"; changed=1; }; done
done
if [ "$changed" = 0 ]; then echo "L1 scene and assets unchanged"; fi
rm -rf "$before"
if [ "$name" != bolt_sort_v0 ]; then python -m tools.freeze_initial_states "$task"; fi
python -m tools.verify_states "$task" | tail -1
echo "duplicate state hashes: $(grep -o 'hash: "[0-9a-f]*"' "$task/task.yaml" | sort | uniq -d | wc -l)"
python -m rrl.assets.physics assets/bolts --scene scenes/bolt_sort_v0/scene.xml 2>&1 | grep -E 'PASS|FAIL' | cut -c1-110 || true
out="$R/${name}_${tag}_${solution}"
states=$(python -c "import yaml,sys; print(' '.join((r['id'] if isinstance(r, dict) else r) for r in yaml.safe_load(open('$task/task.yaml', encoding='utf-8'))['init_states']))")
case "$solution" in
  none) ;;
  admit)
    rm -rf "$out"
    export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
    python -m rrl admit --task "$task" -o "$out" --workers ${WORKERS:-10} >"$out.admit.log" 2>&1 && echo "ADMIT EXIT 0" || echo "ADMIT EXIT $?"
    grep -E '^- (PASS|FAIL)' "$out/report.md" || tail -20 "$out.admit.log" ;;
  wrong)
    rm -rf "$out"
    set -- $states
    python -m tools.wrong_check "$task" --states $1 $2 -o "$out" 2>&1 | grep -E 'OK|BAD|ERROR|ALL|SOME' || true ;;
  path)
    for s in ${STATES:-$states}; do
      for sub in ${SUBJECTS:-reference}; do
        echo "== $s $sub"; python -m tools.path_check "$task" --init "$s" --subject "solutions.yaml#$sub" 2>&1 | tail -${LINES_PER:-12}
      done
    done ;;
  *)
    rm -rf "$out"
    python -m rrl run-batch --task "$task" --subject "solutions.yaml#$solution" --workers ${WORKERS:-10} -o "$out" >/dev/null 2>&1 || true
    python -m tools.run_peek "$out" | tail -21 ;;
esac
echo "FINISHED $name"
