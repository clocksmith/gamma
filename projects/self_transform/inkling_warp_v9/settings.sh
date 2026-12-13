set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6
echo "[run-contract] run_name=iw9 pairs_input_spec=$1 resume_from=none resume_stage=none decode=binary eval_dataset_paths=$1 device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
