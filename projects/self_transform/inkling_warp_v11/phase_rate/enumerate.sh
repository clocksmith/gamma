#!/bin/bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/generate"; rmdir "$tmp"' EXIT
echo "[run-contract] run_name=iw11-phase-rate pairs_input_spec=PLAN.md resume_from=none resume_stage=none decode=minimum_motion eval_dataset_paths=all_classes device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e orbits.tsv
shasum -a 256 -c ENUM.sha256
nice -n 10 python3 -B alphabets.py >small.json
nice -n 10 c++ -std=c++17 -O3 -Wall -Wextra -Werror classes.cpp -o "$tmp/generate"
time nice -n 10 "$tmp/generate" >orbits.tsv
wc -l orbits.tsv
