#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
opts=(-std=c11 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -O3 -shared -fPIC)
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_DYNAMIC=false
export PYTHONPATH=$PWD/../narrow_merge:$PWD/../narrow_cpu
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export LIB_FAST=$tmp/changes.so
if [[ $(uname -s) == Darwin ]];then
  export OMP_NUM_THREADS=1
  cc "${opts[@]}" alternatives.c -lm -o "$LIB_FAST"
else
  export OMP_NUM_THREADS=6
  gcc "${opts[@]}" -fopenmp -march=native -mprefer-vector-width=512 alternatives.c -lcrypto -lm -o "$LIB_FAST"
fi
if [[ $1 == fixture ]];then
    nice -n 15 python3 -B test_controls.py
else
    nice -n 15 python3 -B contrast.py "$1" "$2"
fi
