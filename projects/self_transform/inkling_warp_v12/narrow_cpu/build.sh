#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=$PWD/../narrow_merge PYTHONDONTWRITEBYTECODE=1
export OMP_DYNAMIC=false MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
flags=(-std=c11 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -O3 -shared -fPIC)
w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
export LIB_FAST=$w/libfast.so
if [[ $(uname -s) == Darwin ]]; then
    export OMP_NUM_THREADS=1
    cc "${flags[@]}" registered.c -lm -o "$LIB_FAST"
else
    export OMP_NUM_THREADS=6
    gcc "${flags[@]}" -fopenmp -march=native -mprefer-vector-width=512 registered.c -lcrypto -lm -o "$LIB_FAST"
fi
case "$1" in
 --checks) python3 -B synthetic.py ;;
 --time|--smoke) python3 -B race.py "$1" ;;
 *) exit 2 ;;
esac
