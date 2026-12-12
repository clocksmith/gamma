#!/bin/sh
set -eu
umask 077
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6
gcc -O3 -fopenmp -fPIC -shared -Wall -Werror expert.c -lm -o expert.so
exec nice -n 10 timeout 600 python3 -Bu "$@"
