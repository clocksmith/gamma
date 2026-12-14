#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH=$PWD/../narrow_merge
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export TRAJECTORY_LIB=$tmp/driver.so
cc -std=c11 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -shared -fPIC -O3 trajectory.c -lm -o "$TRAJECTORY_LIB"
nice -n 15 python3 -B trial.py "$1"
