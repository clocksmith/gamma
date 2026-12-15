#!/usr/bin/env bash
# Source from the ST14 directory. Only CPU is permitted in this run.
set -euo pipefail
umask 077
export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1
export TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export PYTHON_BIN="${PYTHON_BIN:-/usr/bin/python3}"
: "${MODEL:?set MODEL to the pinned local Inkling checkpoint}"
test -s "$MODEL/manifest.json"
test -e ../inkling_warp_v13/bhl.c
