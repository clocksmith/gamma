#!/bin/bash
set -eu
umask 077
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6
sha256sum -c TAIL.sha256
gcc -O3 -fopenmp -fPIC -shared -Wall -Werror expert.c -lm -o expert.so
exec nice -n 10 timeout --kill-after=10s 720s python3 -Bu tail_probe.py
