#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v12
test -f PRECISION.sha256
mkdir -p split_bits/{stress,src}
cp "$v"/split_bits/{PLAN.md,TRAJECTORY.md,start.sh,stage.sh,lock.sh,compile.sh,split.c,grid.py,split_check.py,split_forward.py,audit_split.py,matrices.jsonl,trials.json} split_bits/
cp "$v"/range/{range.c,cells_range.py} "$v"/stress/bridge.c "$v"/lifts/{pair.c,cycle.inc} "$v"/residues/residue.c split_bits/src/
cp "$v"/stress/trials.json split_bits/stress/
cp "$v"/split_bits/LOCK.sha256 SPLIT.sha256
shasum -a 256 -c SPLIT.sha256
