#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md TRAJECTORY.md start.sh stage.sh lock.sh compile.sh split.c {grid,split_check,split_forward,audit_split}.py \
    matrices.jsonl trials.json|sed 's@  @  split_bits/@'
shasum -a 256 ../range/{range.c,cells_range.py} ../stress/bridge.c ../lifts/{pair.c,cycle.inc} ../residues/residue.c|sed -E 's@  ../[^/]*/@  split_bits/src/@'
shasum -a 256 ../stress/trials.json|sed 's@  ../@  split_bits/@'
printf '%s  PRECISION.sha256\n' "$(shasum -a 256 ../precision/LOCK.sha256|cut -d' ' -f1)"
