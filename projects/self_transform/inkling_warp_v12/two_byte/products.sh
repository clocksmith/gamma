#!/usr/bin/env bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-direct-products pairs_input_spec=BF16-at-rest,FP16-active resume_from=none resume_stage=none decode=greedy eval_dataset_paths=synthetic,original-sites device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
cd "$(dirname "$0")"
shasum -a 256 -c LOCK.sha256
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 OMP_DYNAMIC=false
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export PRODUCT_LIB=$PWD/product.so
test ! -e "$PRODUCT_LIB"
bash compile.sh
if [[ $(uname -s) = Darwin ]];then n=apple;export OMP_NUM_THREADS=1;else n=amd;export OMP_NUM_THREADS=6;fi
nice -n 12 python3 -B test_product.py --test >synthetic-"$n".json
nice -n 12 python3 -B ../response/handoff.py --send "$MODEL" | nice -n 12 python3 -B test_product.py --actual >real-"$n".json
python3 -B check_product.py "$n"
