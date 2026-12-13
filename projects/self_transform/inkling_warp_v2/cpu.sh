#!/bin/bash
set -eu
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6
sha256sum -c CPU.sha256 >&2
gcc -O3 -fopenmp -fPIC -shared -Wall -Werror expert.c -lm -o expert.so
exec nice -n 12 timeout --kill-after=10s 25m python3 -Bu matched.py
